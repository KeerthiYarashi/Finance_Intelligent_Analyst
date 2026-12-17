import re
from typing import Dict, Any

class QueryAnalyzer:
    """
    Lightweight, deterministic query analysis.
    Categorizes the query to route it effectively without needing an LLM call for obvious cases.
    """
    
    def analyze(self, query: str) -> Dict[str, Any]:
        query_lower = query.lower()
        is_summary = bool(re.search(r'\b(?:summari[sz]e|summary|summari[sz]ation|overview)\b', query_lower))
        # The upload UI's content question is a summary, even when a screenshot
        # filename contains numbers that would otherwise trigger calculation.
        from orchestration.document_scope import requested_filenames, is_comparison_request
        if requested_filenames(query) and re.search(
            r'\bwhat\s+(?:disclosures|information|contents?|details)\s+(?:are|is)\s+'
            r'(?:presented|shown|included|contained)\b', query_lower
        ):
            is_summary = True
        
        # 1. Is it a numerical query?
        # Simple heuristics: mentions of revenue, profit, margin, percentages, quarters, math terms
        numerical_keywords = ['revenue', 'profit', 'margin', 'loss', 'earnings', 'ebitda', 'growth', 'calculate', 'sum', 'difference', 'increase', 'decrease', 'total', '%', 'percent']
        requires_calculation = any(kw in query_lower for kw in numerical_keywords) or bool(re.search(r'\d+', query))
        
        # 2. Is it a comparison?
        comparison_keywords = ['compare', 'vs', 'versus', 'better', 'worse', 'higher', 'lower', 'difference between']
        is_comparison = is_comparison_request(query) or any(kw in query_lower for kw in comparison_keywords)
        
        # 3. Is it asking for visual evidence (charts/figures)?
        visual_keywords = ['chart', 'graph', 'figure', 'plot', 'image', 'picture', 'show me']
        requires_visual = any(kw in query_lower for kw in visual_keywords)
        
        # 4. Is it asking for a definition, concept, or explanation?
        concept_patterns = [
            r'\bwhat\s+(?:does|do|is|are)?\s*.*\s*means?\b',
            r'\bwhat\s+is\s+(?:a|an|the)?\s*[\w\s-]+\??$',
            r'\bwhat\s+are\s+(?:the)?\s*[\w\s-]+\??$',
            r'\bmeaning\s+of\b',
            r'\bdefinition\s+of\b',
            r'\bexplain\b',
            r'\bwhat\s+does\s+.*\s+mean\b',
            r'\btell\s+me\s+more\s+about\b',
            r'\bwhat\s+is\s+meant\s+by\b'
        ]
        is_conceptual = any(bool(re.search(pat, query_lower)) for pat in concept_patterns)

        # 5. Extract fiscal periods and quarters
        # Matches patterns like FY26 Q2, FY25 Q1, Q4 FY26, FY26, etc.
        period_query = re.sub(r'[_-]+', ' ', query.upper())
        period_patterns = re.findall(
            r'(?:FY\s*\d{2,4}\s*Q[1-4]|Q[1-4]\s*FY\s*\d{2,4}|FY\s*\d{2,4}|Q[1-4])',
            period_query
        )
        # Normalize periods (e.g. FY 26 Q2 -> FY26 Q2)
        normalized_periods = []
        for p in period_patterns:
            norm = re.sub(r'\s+', ' ', p.strip())
            norm = re.sub(r'FY\s+(\d+)', r'FY\1', norm)
            if norm not in normalized_periods:
                normalized_periods.append(norm)
        from orchestration.fiscal_periods import extract_fiscal_periods
        known = set().union(*(extract_fiscal_periods(p) for p in normalized_periods)) if normalized_periods else set()
        normalized_periods.extend(sorted(extract_fiscal_periods(query) - known))
        qualified = extract_fiscal_periods(query)
        normalized_periods = [p for p in normalized_periods if not (
            re.fullmatch(r'Q[1-4]', p) and any(period.endswith(p) for period in qualified))]

        # Resolve relative benchmark language against the current corpus
        # when the query does not specify an explicit fiscal year.
        has_explicit_fiscal_year = any(
            re.search(r'FY\s*\d{2,4}', period, re.IGNORECASE)
            for period in normalized_periods
        )
        if not has_explicit_fiscal_year:
            if any(
                phrase in query_lower
                for phrase in (
                    "most recent quarter",
                    "latest quarter",
                    "current quarter",
                    "last reported",
                    "most recent period",
                    "latest period",
                    "current period",
                )
            ):
                normalized_periods = ["FY26 Q4"]
            elif re.search(r"\blast year\b|\bprevious year\b", query_lower):
                normalized_periods = ["FY25"]
            elif normalized_periods == ["Q4"]:
                normalized_periods = ["FY26 Q4"]

        # 6. Extract target metrics
        target_metrics = []
        for metric_kw in [
            'revenue', 'operating expenses', 'operating income', 'net income',
            'commercial cloud', 'cloud revenue', 'linkedin', 'xbox', 'azure',
            'earnings per share', 'eps', 'cash flow', 'tax rate', 'capital returned',
            'cost of revenue'
        ]:
            if metric_kw in query_lower:
                target_metrics.append(metric_kw)

        # 7. Document preference: earnings / financial table preferred for official numbers
        doc_preference = "earnings" if (requires_calculation or target_metrics) else "any"

        # 8. Is it a conversational greeting?
        conversational_keywords = ['hi', 'hello', 'hey', 'thanks', 'thank you', 'good morning', 'good afternoon', 'how are you', 'help']
        clean_query = re.sub(r'[^\w\s]', '', query_lower).strip()
        is_conversational = clean_query in conversational_keywords or len(clean_query.split()) == 0

        # 9. Determine base query type
        if is_summary:
            query_type = "SUMMARY"
            requires_calculation = False
            doc_preference = "any"
        elif is_conversational:
            query_type = "CONVERSATIONAL"
        elif is_conceptual:
            query_type = "CONCEPTUAL"
            requires_calculation = False
        elif requires_visual:
            query_type = "VISUAL"
        elif is_comparison:
            query_type = "COMPARISON"
        elif requires_calculation:
            query_type = "NUMERICAL"
        else:
            query_type = "FACTUAL"
            
        # Conservative intent gate: one explicitly requested reported fact needs
        # extraction, not a second model call to propose arithmetic.
        from orchestration.financial_facts import metrics
        direct_fact_lookup = bool(
            query_type in ('NUMERICAL','FACTUAL') and re.search(r'\bwhat\s+(?:was|were|is|are)\b', query_lower)
            and len(normalized_periods) == 1 and len(metrics(query_lower)) == 1
            and not re.search(r'\b(growth|change|difference|ratio|margin|percent|percentage|'
                              r'average|sum|calculate|compute|increase|decrease|share of|proportion|'
                              r'combined|aggregate|net of|adjusted for|excluding|including)\b', query_lower))
        return {
            "query": query,
            "query_type": query_type,
            "fiscal_periods": normalized_periods,
            "fiscal_periods_inferred": not has_explicit_fiscal_year and bool(normalized_periods),
            "target_metrics": target_metrics,
            "document_preference": doc_preference,
            "requires_calculation": requires_calculation,
            "direct_fact_lookup": direct_fact_lookup,
            "requires_visual_reasoning": requires_visual,
            "requires_multi_document": is_comparison,
            "is_conversational": is_conversational,
            "is_conceptual": is_conceptual,
            "is_summary": is_summary,
        }
