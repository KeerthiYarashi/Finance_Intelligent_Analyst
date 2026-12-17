import json
import logging
from typing import Dict, Any, Optional, List

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# FAILURE TAXONOMY
# ---------------------------------------------------------------------------

class FailureType:
    NUMERICAL_ERROR = "NUMERICAL_ERROR"
    CITATION_ERROR = "CITATION_ERROR"
    EVIDENCE_GROUNDING_ERROR = "EVIDENCE_GROUNDING_ERROR"
    UNSUPPORTED_CLAIM = "UNSUPPORTED_CLAIM"
    OTHER_VALIDATION_FAILURE = "OTHER_VALIDATION_FAILURE"
    UNCLASSIFIABLE = "UNCLASSIFIABLE"


class FailureClassifier:
    """
    Deterministic classifier that maps validator issues to a single
    FailureType.  Priority order (first match wins):

        NUMERICAL_ERROR  >  CITATION_ERROR  >  EVIDENCE_GROUNDING_ERROR
        >  UNSUPPORTED_CLAIM  >  OTHER_VALIDATION_FAILURE  >  UNCLASSIFIABLE
    """

    def classify(self, validation_result: Dict[str, Any]) -> str:
        """Return the dominant FailureType for the given validation result."""
        issues = validation_result.get("issues", [])
        if not issues:
            return FailureType.UNCLASSIFIABLE

        has_numerical = False
        has_citation = False
        has_evidence = False

        for issue in issues:
            level = issue.get("level", "")
            if level == "numerical":
                has_numerical = True
            elif level == "citation":
                has_citation = True
            elif level == "evidence":
                has_evidence = True

        # Priority order
        if has_numerical:
            return FailureType.NUMERICAL_ERROR
        if has_citation:
            return FailureType.CITATION_ERROR
        if has_evidence:
            return FailureType.EVIDENCE_GROUNDING_ERROR

        return FailureType.OTHER_VALIDATION_FAILURE


# ---------------------------------------------------------------------------
# RETRY STRATEGIES  (one per FailureType)
# ---------------------------------------------------------------------------

class _RetryStrategy:
    """Base class. Each subclass builds a targeted retry prompt."""

    def build_prompt(
        self,
        question: str,
        original_answer: str,
        context_str: str,
        issues: List[Dict[str, Any]],
        calculation_result: Optional[Dict[str, Any]] = None,
    ) -> str:
        raise NotImplementedError


class NumericalRetryStrategy(_RetryStrategy):
    """Calculator result is available — force the LLM to use it."""

    def build_prompt(self, question, original_answer, context_str, issues, calculation_result=None):
        calc_block = ""
        if calculation_result and calculation_result.get("status") == "SUCCESS":
            calc_block = (
                f"\nDETERMINISTIC CALCULATOR RESULT (MANDATORY):\n"
                f"Operation: {calculation_result.get('operation')}\n"
                f"Result: {calculation_result.get('result')} {calculation_result.get('unit')}\n"
                f"Formula: {calculation_result.get('formula')}\n"
                f"You MUST state this exact numerical result. Any other number is WRONG.\n"
            )

        issues_text = "\n".join(
            f"- {iss.get('detail', '')}" for iss in issues if iss.get("level") == "numerical"
        )

        return (
            "You are a financial analyst. Your previous answer contained a NUMERICAL ERROR.\n\n"
            f"QUESTION:\n{question}\n\n"
            f"NUMERICAL ISSUES:\n{issues_text}\n\n"
            f"{calc_block}\n"
            f"RULES:\n"
            f"- Use ONLY the calculator result for any numerical claim.\n"
            f"- If the result is negative, say 'decreased' or 'declined', not 'increased'.\n"
            f"- Do not invent any number not provided by the calculator or the context.\n"
            f"- If evidence is insufficient, state: \"Insufficient evidence to answer this question.\"\n\n"
            f"CONTEXT:\n{context_str}\n"
        )


class CitationRetryStrategy(_RetryStrategy):
    """Remove or replace invalid citations."""

    def build_prompt(self, question, original_answer, context_str, issues, calculation_result=None):
        issues_text = "\n".join(
            f"- {iss.get('detail', '')}" for iss in issues if iss.get("level") == "citation"
        )

        return (
            "You are a financial analyst. Your previous answer contained INVALID CITATIONS.\n\n"
            f"QUESTION:\n{question}\n\n"
            f"YOUR PREVIOUS ANSWER:\n{original_answer}\n\n"
            f"CITATION ISSUES:\n{issues_text}\n\n"
            f"RULES:\n"
            f"- Rewrite the answer removing all invalid citations.\n"
            f"- Only cite evidence IDs that appear in the CONTEXT below.\n"
            f"- Do not invent new facts. Keep the same factual content if supported.\n"
            f"- If evidence is insufficient, state: \"Insufficient evidence to answer this question.\"\n\n"
            f"CONTEXT:\n{context_str}\n"
        )


class EvidenceGroundingRetryStrategy(_RetryStrategy):
    """Constrain the answer strictly to what appears in context."""

    def build_prompt(self, question, original_answer, context_str, issues, calculation_result=None):
        issues_text = "\n".join(
            f"- {iss.get('detail', '')}" for iss in issues if iss.get("level") == "evidence"
        )

        calc_block = ""
        if calculation_result and calculation_result.get("status") == "SUCCESS":
            calc_block = (
                f"\nCALCULATOR RESULT:\n"
                f"Result: {calculation_result.get('result')} {calculation_result.get('unit')}\n"
                f"Use this result if the question requires a numerical answer.\n"
            )

        return (
            "You are a financial analyst. Your previous answer contained claims "
            "that could not be verified against the supplied evidence.\n\n"
            f"QUESTION:\n{question}\n\n"
            f"YOUR PREVIOUS ANSWER:\n{original_answer}\n\n"
            f"EVIDENCE GROUNDING ISSUES:\n{issues_text}\n\n"
            f"RULES:\n"
            f"- Rewrite the answer using ONLY values and facts from the CONTEXT below.\n"
            f"- Use the exact wording from the context for dollar amounts and figures.\n"
            f"- Do not paraphrase numbers in a way that changes their format (e.g. do not add '$' if the context does not use '$').\n"
            f"- If evidence is insufficient, state: \"Insufficient evidence to answer this question.\"\n"
            f"{calc_block}\n"
            f"CONTEXT:\n{context_str}\n"
        )


class ConservativeRetryStrategy(_RetryStrategy):
    """Generic conservative retry — tighten evidence constraints."""

    def build_prompt(self, question, original_answer, context_str, issues, calculation_result=None):
        issues_text = "\n".join(
            f"- [{iss.get('level', 'unknown').upper()}] {iss.get('detail', '')}"
            for iss in issues
        )

        return (
            "You are a financial analyst. Your previous answer was flagged by a validator.\n\n"
            f"QUESTION:\n{question}\n\n"
            f"YOUR PREVIOUS ANSWER:\n{original_answer}\n\n"
            f"VALIDATION ISSUES:\n{issues_text}\n\n"
            f"RULES:\n"
            f"- Rewrite the answer fixing ALL issues listed above.\n"
            f"- Use ONLY the provided context. Do not add unsupported claims.\n"
            f"- Preserve numerical accuracy from any calculator results.\n"
            f"- If evidence is insufficient, state: \"Insufficient evidence to answer this question.\"\n\n"
            f"CONTEXT:\n{context_str}\n"
        )


# Map FailureType → Strategy
_STRATEGY_MAP = {
    FailureType.NUMERICAL_ERROR: NumericalRetryStrategy(),
    FailureType.CITATION_ERROR: CitationRetryStrategy(),
    FailureType.EVIDENCE_GROUNDING_ERROR: EvidenceGroundingRetryStrategy(),
    FailureType.UNSUPPORTED_CLAIM: ConservativeRetryStrategy(),
    FailureType.OTHER_VALIDATION_FAILURE: ConservativeRetryStrategy(),
    # UNCLASSIFIABLE → no retry
}


# ---------------------------------------------------------------------------
# TARGETED RETRY ORCHESTRATOR
# ---------------------------------------------------------------------------

class TargetedRetry:
    """
    Phase 15 — Targeted Retry.

    After Phase 14 self-correction, if the validation status is still FAIL,
    classify the failure and apply exactly ONE targeted retry strategy.

    Non-negotiable rules:
    - Maximum 1 retry
    - No retry loops
    - UNCERTAIN → NO_RETRY
    - UNCLASSIFIABLE → NO_RETRY
    - Preserve original answer and all validation history
    - FAIL → UNCERTAIN is improvement, not success
    - Only FAIL → PASS is successful validation recovery
    """

    def __init__(self, llm_gateway):
        self.llm_gateway = llm_gateway
        self.classifier = FailureClassifier()

    def should_retry(self, validation_result: Dict[str, Any]) -> bool:
        """Only retry on FAIL. Never on UNCERTAIN or PASS."""
        status = validation_result.get("status", "PASS")
        if status != "FAIL":
            return False
        failure_type = self.classifier.classify(validation_result)
        return failure_type != FailureType.UNCLASSIFIABLE

    def retry(
        self,
        question: str,
        current_answer: str,
        context_str: str,
        validation_result: Dict[str, Any],
        calculation_result: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Execute exactly one targeted retry.

        Returns a complete audit trail:
        {
            "retried": bool,
            "failure_type": str,
            "strategy": str,
            "retry_answer": str or None,
            "pre_retry_validation": dict,
            "pre_retry_answer": str,
            "attempts": int,
        }
        """
        failure_type = self.classifier.classify(validation_result)

        # Build the audit trail skeleton
        audit = {
            "retried": False,
            "failure_type": failure_type,
            "strategy": None,
            "retry_answer": None,
            "pre_retry_validation": validation_result,
            "pre_retry_answer": current_answer,
            "attempts": 0,
        }

        if not self.should_retry(validation_result):
            audit["strategy"] = "NO_RETRY"
            return audit

        strategy = _STRATEGY_MAP.get(failure_type)
        if strategy is None:
            audit["strategy"] = "NO_RETRY"
            return audit

        audit["strategy"] = type(strategy).__name__

        issues = validation_result.get("issues", [])
        prompt = strategy.build_prompt(
            question=question,
            original_answer=current_answer,
            context_str=context_str,
            issues=issues,
            calculation_result=calculation_result,
        )

        try:
            from orchestration.usage_tracking import tracked_invoke
            invoker = self.llm_gateway.llm
            if getattr(self.llm_gateway, 'provider', None) == 'groq':
                from orchestration.query_analyzer import QueryAnalyzer
                query_type = QueryAnalyzer().analyze(question)['query_type']
                invoker = invoker.bind(max_tokens=self.llm_gateway.answer_token_budget(query_type))
            response = tracked_invoke(invoker, prompt,
                                      provider=getattr(self.llm_gateway, 'provider', None),
                                      model=getattr(self.llm_gateway, 'model', None))
            retry_text = response.content
            if isinstance(retry_text, list):
                retry_text = "".join(
                    block.get("text", "") if isinstance(block, dict) else str(block)
                    for block in retry_text
                )

            audit["retried"] = True
            audit["retry_answer"] = retry_text
            audit["attempts"] = 1
            return audit

        except Exception as e:
            logger.error(f"Targeted retry failed: {e}", exc_info=True)
            audit["attempts"] = 1
            audit["error"] = str(e)
            return audit
