import re
import json
import logging
from typing import Dict, Any, List, Optional
from orchestration.fiscal_periods import contains_period, extract_fiscal_periods

logger = logging.getLogger(__name__)

# Tolerance for numerical comparison (relative, e.g. 0.02 = 2%)
NUMERICAL_TOLERANCE_RELATIVE = 0.02
# Absolute tolerance for small values near zero
NUMERICAL_TOLERANCE_ABSOLUTE = 0.5


def validate_temporal_alignment(
    query_period: str, retrieved_chunks: List[Dict[str, Any]]
) -> str:
    """Return PASS only when retrieved evidence includes the requested period."""
    if not query_period:
        return "PASS"

    for chunk in retrieved_chunks or []:
        metadata = chunk.get("metadata") or {}
        if not isinstance(metadata, dict):
            metadata = {}
        period = metadata.get("period") or chunk.get("period")
        period_text = str(period or "").lower()
        if not period_text:
            period_text = " ".join(
                str(chunk.get(key) or "")
                for key in ("document_id", "source_file", "content")
            ).lower()
        if contains_period(period_text, query_period):
            return "PASS"

    return "TEMPORAL_MISMATCH_FAIL"


class EvidenceValidator:
    """
    Phase 13 — Evidence Validator.

    An inspection-only layer that checks whether the generated answer
    is actually supported by the supplied evidence, calculation, and citations.

    It returns PASS / FAIL / UNCERTAIN but does NOT modify the answer.
    """

    def __init__(self):
        pass

    # ------------------------------------------------------------------
    # PUBLIC API
    # ------------------------------------------------------------------

    def validate(
        self,
        question: str,
        answer: str,
        context_str: str,
        sources: List[Dict[str, Any]],
        calculation_result: Optional[Dict[str, Any]] = None,
        analysis: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Run all validation layers and return a structured ValidationResult.
        """
        issues: List[Dict[str, Any]] = []

        # Collect all evidence IDs that were actually supplied
        supplied_evidence_ids = set()
        for src in sources:
            for eid in src.get("evidence_ids", []):
                supplied_evidence_ids.add(eid)

        # --- Level 1: Citation validation ---
        citation_results = self._validate_citations(answer, supplied_evidence_ids)
        for cr in citation_results:
            if cr["status"] == "FAIL":
                issues.append({
                    "level": "citation",
                    "detail": cr["detail"],
                    "cited_id": cr.get("evidence_id"),
                })

        if analysis and analysis.get('document_ids') is not None:
            outside = [s.get('document_id') for s in sources
                       if s.get('document_id') not in analysis['document_ids']]
            if outside:
                issues.append({'level': 'evidence', 'severity': 'hard_fail',
                               'detail': 'Evidence includes documents outside the explicitly requested files.',
                               'document_ids': outside})

        # --- Level 2: Numerical validation (if applicable) ---
        numerical_validation = None
        is_numerical = (
            analysis and analysis.get("query_type") == "NUMERICAL"
        )

        if is_numerical and calculation_result:
            numerical_validation = self._validate_numerical(
                answer, calculation_result, supplied_evidence_ids
            )
            for nv_issue in numerical_validation.get("issues", []):
                issues.append({"level": "numerical", **nv_issue})
        elif is_numerical:
            numerical_validation = self._validate_explicit_quantities(answer, context_str, sources, question=question)
            issues.extend({'level': 'numerical', **issue} for issue in numerical_validation['issues'])
        else:
            numerical_validation = {"status": "NOT_APPLICABLE"}
            if not calculation_result:
                explicit = self._validate_explicit_quantities(answer, context_str, sources, question=question)
                issues.extend({'level': 'numerical', **issue} for issue in explicit['issues'])

        # Check local metric/period associations where the prose parser can bind
        # them unambiguously. Table-column inference is deliberately excluded.
        fact_validation = self._validate_fact_bindings(question, answer, context_str, sources)
        issues.extend({'level': 'evidence', **issue} for issue in fact_validation['issues'])
        for number in re.findall(r'\bSOURCE\s+(\d+)\b', answer, re.I):
            if not 1 <= int(number) <= len(sources):
                issues.append({'level': 'citation', 'severity': 'hard_fail',
                               'detail': f'SOURCE {number} is outside the supplied source list.'})

        # --- Level 2b: Fiscal period alignment ---
        period_validation = self._validate_fiscal_period_alignment(
            question, answer, context_str, sources, analysis
        )
        for pv_issue in period_validation.get("issues", []):
            issues.append({"level": "temporal", **pv_issue})

        # --- Level 3: Evidence grounding (lightweight) ---
        evidence_grounding = self._validate_evidence_grounding(
            answer, context_str, supplied_evidence_ids
        )
        for eg_issue in evidence_grounding.get("issues", []):
            issues.append({"level": "evidence", **eg_issue})

        # --- Determine overall status ---
        if any(i.get("severity") == "hard_fail" for i in issues):
            overall_status = "FAIL"
        elif len(issues) > 0:
            has_fail = any(
                i.get("level") in ("numerical", "citation", "temporal", "evidence")
                for i in issues
            )
            overall_status = "FAIL" if has_fail else "PASS"
        else:
            overall_status = "PASS"

        # Check if answer is an abstention
        if self._is_abstention(answer):
            # Abstention is valid if evidence is insufficient
            overall_status = "PASS"
            issues = []

        return {
            "status": overall_status,
            "question": question,
            "citation_results": citation_results,
            "numerical_validation": numerical_validation,
            "period_validation": period_validation,
            "fact_validation": fact_validation,
            "evidence_grounding": evidence_grounding.get("status", "NOT_APPLICABLE"),
            "issues": issues,
            "validated_evidence_ids": list(supplied_evidence_ids),
        }

    # ------------------------------------------------------------------
    # CITATION VALIDATION
    # ------------------------------------------------------------------

    @staticmethod
    def _is_derived_from_supported(claim: Dict[str, Any], supported: List[Dict[str, Any]], question: str) -> bool:
        """Allow computed percentages or differences when mathematically derivable from supported operands."""
        if not re.search(r'\b(?:percent|percentage|change|growth|margin|ratio|difference|calculate|compare|qoq|yoy)\b|%', question or '', re.I):
            return False
        try:
            target = float(claim['value'])
        except (TypeError, ValueError):
            return False
        unit = claim.get('unit')
        amounts = []
        for s in supported:
            if s.get('unit') == 'amount':
                try:
                    amounts.append((float(s['value']), s.get('currency') or ''))
                except (TypeError, ValueError):
                    pass
        if unit == 'percent':
            for i, (a, cur_a) in enumerate(amounts):
                for j, (b, cur_b) in enumerate(amounts):
                    if i == j or cur_a != cur_b or a == 0:
                        continue
                    pct_change = (b - a) / abs(a) * 100.0
                    pct_ratio = (b / a) * 100.0
                    if abs(abs(target) - abs(pct_change)) <= 0.25 or abs(target - pct_ratio) <= 0.25:
                        return True
        elif unit == 'amount':
            claim_cur = claim.get('currency') or ''
            for i, (a, cur_a) in enumerate(amounts):
                if claim_cur and cur_a and claim_cur != cur_a:
                    continue
                for j, (b, cur_b) in enumerate(amounts):
                    if i == j or cur_a != cur_b:
                        continue
                    diff = b - a
                    total = b + a
                    tol = max(abs(target) * 0.015, 1e-6)
                    if abs(target - diff) <= tol or abs(target - total) <= tol:
                        return True
        return False

    def _validate_explicit_quantities(self, answer, context_str, sources, question: str = ''):
        from orchestration.financial_facts import quantities, same_quantity, table_quantities
        if self._is_abstention(answer):
            return {'status': 'PASS', 'issues': []}
        # Prefer content over formatting metadata so source IDs cannot supply a
        # missing value. Older callers without chunk text can supply raw context.
        content = '\n'.join(s.get('content') or '' for s in sources)
        if not content.strip():
            content = context_str
        supported = quantities(content) + [item['quantity'] for source in sources for item in table_quantities(source)]
        issues = []
        for claim in quantities(answer):
            if not any(same_quantity(claim, candidate) for candidate in supported):
                if self._is_derived_from_supported(claim, supported, question):
                    continue
                issues.append({'severity': 'hard_fail', 'claim': claim['raw'],
                               'detail': f"Explicit financial quantity '{claim['raw']}' is not supported with the same unit and currency."})
        return {'status': 'FAIL' if issues else 'PASS', 'issues': issues}

    def _validate_fact_bindings(self, question, answer, context_str, sources):
        from orchestration.financial_facts import (facts, source_facts, same_fact, table_quantities,
                                                   same_quantity, consistent_with_reported_rounding)
        if self._is_abstention(answer):
            return {'status': 'PASS', 'issues': [], 'checked_claims': 0}
        periods = extract_fiscal_periods(question)
        default = next(iter(periods)) if len(periods) == 1 else None
        claims = facts(answer, default)
        supplied = [f for source in sources for f in source_facts(source)]
        table_values = [item for source in sources for item in table_quantities(source)]
        if not supplied and not any(s.get('content') for s in sources):
            supplied = facts(context_str)
        issues, checked = [], 0
        for claim in claims:
            # Do not claim complete verification when evidence cannot be parsed.
            comparable = [f for f in supplied if f['metric'] == claim['metric']]
            if comparable:
                checked += 1
                table_support = any(
                    item['metric'] == claim['metric']
                    and same_quantity(claim['quantity'], item['quantity'])
                    and item.get('period') == claim['period']
                    for item in table_values
                )
                prose_support = any(same_fact(claim, candidate) for candidate in comparable)
                exact_table_support = any(
                    item['metric'] == claim['metric']
                    and same_quantity(claim['quantity'], item['quantity'])
                    for item in table_values
                )
                rounding_support = exact_table_support and any(
                    candidate['period'] == claim['period']
                    and consistent_with_reported_rounding(claim['quantity'], candidate['quantity'])
                    for candidate in comparable
                )
                if not (table_support or prose_support or rounding_support):
                    issues.append({'severity': 'hard_fail', 'claim': claim,
                                   'detail': 'Financial value is not supported for the stated metric and fiscal period.'})
        return {'status': 'FAIL' if issues else 'PASS', 'issues': issues, 'checked_claims': checked}

    def _validate_citations(
        self, answer: str, supplied_evidence_ids: set
    ) -> List[Dict[str, Any]]:
        """
        Find every evidence ID mentioned in the answer and check whether
        it actually exists in the supplied context.
        """
        results = []

        # Match patterns like ev_xxxx, ev_f601d653, etc.
        cited_ids = set(re.findall(r'ev_[a-zA-Z0-9_]+', answer))

        for cid in cited_ids:
            if cid in supplied_evidence_ids:
                results.append({
                    "evidence_id": cid,
                    "status": "PASS",
                    "detail": "Citation exists in supplied context.",
                })
            else:
                results.append({
                    "evidence_id": cid,
                    "status": "FAIL",
                    "detail": f"Citation '{cid}' is NOT present in supplied context.",
                })

        return results

    # ------------------------------------------------------------------
    # NUMERICAL VALIDATION
    # ------------------------------------------------------------------

    def _validate_numerical(
        self,
        answer: str,
        calculation_result: Dict[str, Any],
        supplied_evidence_ids: set,
    ) -> Dict[str, Any]:
        """
        Validate the full numerical chain:
        1. Calculator status
        2. Input provenance
        3. Answer consistency with calculator result
        """
        issues: List[Dict[str, Any]] = []
        calc_status = calculation_result.get("status")

        # Check 1 — Calculator must have succeeded
        if calc_status != "SUCCESS":
            # Calculator failed. If answer still contains a numerical claim → FAIL.
            numerical_claim = self._extract_first_percentage_or_number(answer)
            if numerical_claim is not None and not self._is_abstention(answer):
                issues.append({
                    "detail": f"Calculator returned '{calc_status}' but answer contains numerical claim: {numerical_claim}.",
                    "severity": "hard_fail",
                })
                return {"status": "FAIL", "issues": issues}
            return {"status": "PASS", "issues": []}

        # Check 2 — Input provenance: every input evidence_id must be in supplied context
        calc_evidence_ids = calculation_result.get("evidence_ids", [])
        for eid in calc_evidence_ids:
            if eid not in supplied_evidence_ids:
                issues.append({
                    "detail": f"Calculator input evidence '{eid}' not in supplied context.",
                    "severity": "hard_fail",
                })

        # Check 3 — Operation consistency (basic: operation must be a known one)
        known_ops = {
            "percentage_change", "percentage_growth", "absolute_difference",
            "ratio", "percentage_of_total", "margin", "sum", "average", "cagr",
        }
        op = calculation_result.get("operation")
        if op not in known_ops:
            issues.append({
                "detail": f"Unknown calculator operation: '{op}'.",
                "severity": "hard_fail",
            })

        # Check 4 — Arithmetic re-verification
        # Re-compute using normalized inputs to verify the result
        recomputed = self._recompute(calculation_result)
        if recomputed is not None:
            expected = calculation_result.get("result")
            if expected is not None and not self._numbers_match(expected, recomputed):
                issues.append({
                    "detail": f"Arithmetic re-verification failed: expected {expected}, recomputed {recomputed}.",
                    "severity": "hard_fail",
                })

        # Check 5 — Answer consistency: does the number in the answer match the calculator?
        calc_result_value = calculation_result.get("result")
        calc_unit = calculation_result.get("unit", "")
        if (calculation_result.get('source_binding') or {}).get('status') == 'PASS':
            from verification.financial_calculation import computed_answer_matches
            if not computed_answer_matches(calculation_result, answer):
                issues.append({'detail': 'Answer does not match the source-bound exact calculation.',
                               'severity': 'hard_fail'})
            return {'status': 'FAIL' if issues else 'PASS', 'issues': issues}
        if calc_result_value is not None:
            answer_numbers = self._extract_all_numbers(answer)
            if answer_numbers:
                matched = any(
                    self._numbers_match(calc_result_value, n)
                    for n in answer_numbers
                )
                if not matched:
                    issues.append({
                        "detail": f"Answer numerical value does not match calculator result ({calc_result_value}).",
                        "found_in_answer": answer_numbers,
                        "severity": "hard_fail",
                    })

        # Check sign consistency
        if calc_result_value is not None and calc_unit == "percent":
            if calc_result_value < 0:
                # Calculator says negative → answer should mention decrease/decline/fell
                increase_words = ["increase", "grew", "growth", "rose", "gained", "higher"]
                if any(w in answer.lower() for w in increase_words):
                    decrease_words = ["decrease", "declined", "fell", "dropped", "lower", "negative"]
                    if not any(w in answer.lower() for w in decrease_words):
                        issues.append({
                            "detail": "Calculator result is negative but answer uses positive language.",
                            "severity": "hard_fail",
                        })
            elif calc_result_value > 0:
                decrease_words = ["decrease", "declined", "fell", "dropped", "loss"]
                if any(w in answer.lower() for w in decrease_words):
                    increase_words = ["increase", "grew", "growth", "rose", "gained", "higher"]
                    if not any(w in answer.lower() for w in increase_words):
                        issues.append({
                            "detail": "Calculator result is positive but answer uses negative language.",
                            "severity": "hard_fail",
                        })

        status = "FAIL" if issues else "PASS"
        return {"status": status, "issues": issues}

    def _recompute(self, calculation_result: Dict[str, Any]) -> Optional[float]:
        """
        Re-compute the result from normalized_inputs and operation.
        Returns None if unable to recompute.
        """
        op = calculation_result.get("operation")
        ni = calculation_result.get("normalized_inputs", {})

        try:
            if op in ("percentage_change", "percentage_growth"):
                old = ni.get("old")
                new = ni.get("new")
                if old is not None and new is not None and old != 0:
                    return (new - old) / abs(old) * 100
            elif op == "absolute_difference":
                old = ni.get("old")
                new = ni.get("new")
                if old is not None and new is not None:
                    return new - old
            elif op == "ratio":
                num = ni.get("numerator")
                den = ni.get("denominator")
                if num is not None and den is not None and den != 0:
                    return num / den
            elif op in ("percentage_of_total", "margin"):
                part = ni.get("part")
                total = ni.get("total")
                if part is not None and total is not None and total != 0:
                    return part / total * 100
            elif op == "sum":
                vals = [v for v in ni.values()]
                if vals:
                    return sum(vals)
            elif op == "average":
                vals = [v for v in ni.values()]
                if vals:
                    return sum(vals) / len(vals)
            elif op == "cagr":
                start = ni.get("start")
                end = ni.get("end")
                years = ni.get("years")
                if start and end and years and start != 0 and years != 0:
                    return ((end / start) ** (1 / years) - 1) * 100
        except Exception:
            pass
        return None

    # ------------------------------------------------------------------
    # FISCAL PERIOD & TEMPORAL ALIGNMENT
    # ------------------------------------------------------------------

    def _validate_fiscal_period_alignment(
        self, question: str, answer: str, context_str: str, sources: List[Dict[str, Any]], analysis: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Validates that the generated answer and cited evidence correspond to the
        target fiscal period requested in the question.
        """
        issues = []
        if self._is_abstention(answer):
            return {"status": "PASS", "issues": []}

        # Extract target fiscal periods from question or analysis
        target_periods = []
        if analysis and analysis.get("fiscal_periods"):
            target_periods = analysis["fiscal_periods"]
        else:
            raw = re.findall(r'(?:FY\s*\d{2,4}\s*Q[1-4]|Q[1-4]\s*FY\s*\d{2,4}|FY\s*\d{2,4})', question.upper())
            target_periods = [re.sub(r'\s+', ' ', p.strip()) for p in raw]

        if not target_periods:
            return {"status": "PASS", "issues": []}

        requested_quarters = {p for period in target_periods for p in extract_fiscal_periods(period) if 'Q' in p}
        answer_quarters = {p for p in extract_fiscal_periods(answer) if 'Q' in p}
        if answer_quarters and requested_quarters and not requested_quarters.issubset(answer_quarters):
            issues.append({
                'detail': 'The answer discusses different fiscal quarters from the question.',
                'severity': 'hard_fail', 'target_periods': sorted(requested_quarters),
                'answer_periods': sorted(answer_quarters),
            })

        # Check if the retrieved sources contain the target period
        evidence_text = context_str + "\n" + "\n".join(
            str(src.get("document_id") or "") + " " + str(src.get("content") or "")
            for src in sources
        )
        # Every requested period must be present, including multi-quarter queries.
        context_has_target = all(contains_period(evidence_text, p) for p in target_periods)

        inferred_period = bool(analysis and analysis.get("fiscal_periods_inferred"))
        if not context_has_target:
            issues.append({
                "detail": f"Question requested {', '.join(target_periods)}, but retrieved evidence does not contain verified data for this period.",
                "severity": "warning" if inferred_period else "hard_fail",
                "target_periods": target_periods
            })

        # Check if all retrieved sources belong to conflicting quarters when single period requested
        is_comparison = (analysis and analysis.get("requires_multi_document", False)) or "compare" in question.lower()
        if not is_comparison and len(target_periods) == 1:
            req_period = target_periods[0].lower().replace(" ", "")
            cited_other_quarter = []
            for src in sources:
                doc = (src.get("document_id") or "").lower()
                for q_num in [1, 2, 3, 4]:
                    q_tag = f"q{q_num}"
                    if q_tag in doc and q_tag not in req_period:
                        cited_other_quarter.append(doc)
            if len(cited_other_quarter) == len(sources) and len(sources) > 0:
                issues.append({
                    "detail": f"All retrieved evidence sources belong to unrequested quarters ({set(cited_other_quarter)}) rather than {target_periods[0]}.",
                    "severity": "warning" if inferred_period else "hard_fail"
                })

        status = "FAIL" if any(
            issue.get("severity") == "hard_fail" for issue in issues
        ) else "PASS"
        return {"status": status, "issues": issues}

    # ------------------------------------------------------------------
    # EVIDENCE GROUNDING (lightweight)
    # ------------------------------------------------------------------

    def _validate_evidence_grounding(
        self, answer: str, context_str: str, supplied_evidence_ids: set
    ) -> Dict[str, Any]:
        """
        Lightweight check: does the answer contain specific numerical values
        or named entities that can be traced to the supplied context?

        This is a heuristic check, not deep semantic analysis.
        """
        issues = []

        # Extract dollar amounts from the answer
        answer_amounts = re.findall(
            r'\$[\d,]+(?:\.\d+)?\s*(?:billion|million|trillion|B|M|T|K)?',
            answer, re.IGNORECASE
        )

        for amt in answer_amounts:
            # Check if this amount appears somewhere in the context
            # Normalize whitespace for comparison
            amt_normalized = re.sub(r'\s+', ' ', amt.strip())
            context_normalized = re.sub(r'\s+', ' ', context_str)
            if amt_normalized.lower() not in context_normalized.lower():
                # The full "$X.X billion" is not in context.
                # Check if context has the same amount with ANY currency prefix
                # (i.e. "$8.2" not in context but "8.2" is — possible currency mismatch)
                num_match = re.search(r'[\d,]+(?:\.\d+)?', amt)
                if num_match:
                    num_str = num_match.group()
                    clean_num = num_str.replace(',', '')
                    matched_in_context = (num_str in context_str or clean_num in context_str)
                    if not matched_in_context:
                        try:
                            val = float(clean_num)
                            ctx_numbers = self._extract_all_numbers(context_str)
                            if any(self._numbers_match(val, n) or 
                                   self._numbers_match(val * 1000, n) or 
                                   self._numbers_match(val / 1000, n) 
                                   for n in ctx_numbers):
                                matched_in_context = True
                        except Exception:
                            pass

                    # Matching the numeric value is not sufficient when the
                    # evidence uses a different currency (for example, EUR
                    # 8.2 versus $8.2).
                    answer_currency = "$"
                    context_currency_tokens = re.findall(
                        r"\b(?:USD|EUR|GBP|JPY|CNY|INR)\b|[€£¥₹]",
                        context_str,
                        re.IGNORECASE,
                    )
                    context_has_dollar = "$" in context_str
                    if (
                        matched_in_context
                        and answer_currency == "$"
                        and context_currency_tokens
                        and not context_has_dollar
                    ):
                        matched_in_context = False
                    
                    if not matched_in_context:
                        issues.append({
                            "detail": f"Dollar amount '{amt}' not found in supplied context.",
                        })

        status = "FAIL" if issues else "PASS"
        return {"status": status, "issues": issues}

    # ------------------------------------------------------------------
    # HELPERS
    # ------------------------------------------------------------------

    def _is_abstention(self, answer: str) -> bool:
        """Check if the answer is an explicit abstention / insufficient evidence."""
        abstention_phrases = [
            "insufficient evidence",
            "cannot be determined",
            "not enough information",
            "unable to determine",
            "no evidence",
            "cannot answer",
            "not available in the provided",
            "not provided in the context",
        ]
        answer_lower = answer.lower()
        return any(phrase in answer_lower for phrase in abstention_phrases)

    def _extract_first_percentage_or_number(self, text: str) -> Optional[float]:
        """Extract the first percentage or standalone number from text."""
        # Match percentages first
        m = re.search(r'([-+]?\d+(?:\.\d+)?)\s*%', text)
        if m:
            return float(m.group(1))
        # Match dollar amounts
        m = re.search(r'\$\s*([-+]?\d+(?:,\d{3})*(?:\.\d+)?)', text)
        if m:
            return float(m.group(1).replace(',', ''))
        return None

    def _extract_all_numbers(self, text: str) -> List[float]:
        """Extract all numbers from text, including percentages."""
        numbers = []
        # Percentages like 26.98%
        for m in re.finditer(r'([-+]?\d+(?:\.\d+)?)\s*%', text):
            numbers.append(float(m.group(1)))
        # Plain numbers like 59.3, 46.7
        for m in re.finditer(r'(?<!\w)([-+]?\d+(?:\.\d+)?)(?!\w)', text):
            val = float(m.group(1))
            if val not in numbers:
                numbers.append(val)
        return numbers

    def _numbers_match(self, expected: float, actual: float) -> bool:
        """
        Check if two numbers match within documented tolerance.

        Tolerance: max(NUMERICAL_TOLERANCE_ABSOLUTE, |expected| * NUMERICAL_TOLERANCE_RELATIVE)
        """
        if expected == actual:
            return True
        tolerance = max(
            NUMERICAL_TOLERANCE_ABSOLUTE,
            abs(expected) * NUMERICAL_TOLERANCE_RELATIVE,
        )
        return abs(expected - actual) <= tolerance
