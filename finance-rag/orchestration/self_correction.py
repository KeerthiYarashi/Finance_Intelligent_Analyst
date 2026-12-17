import json
import logging
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)

# Maximum number of self-correction attempts before giving up
MAX_CORRECTION_ATTEMPTS = 1


class SelfCorrector:
    """
    Phase 14 — Self-Correction.

    When the Evidence Validator returns FAIL or UNCERTAIN, the Self-Corrector
    re-prompts the LLM with the original context PLUS the specific validation
    issues, asking it to produce a corrected answer.

    It does NOT:
    - retry retrieval
    - modify the calculation
    - modify the context
    - call a different model
    - implement targeted retry (Phase 15)
    - implement abstention redesign (Phase 16)

    It uses the SAME LLM, SAME context, SAME calculation result.
    The only difference is the prompt includes validation feedback.
    """

    def __init__(self, llm_gateway):
        """
        Args:
            llm_gateway: The existing LLMGateway instance (reused, not new).
        """
        self.llm_gateway = llm_gateway

    def should_correct(self, validation_result: Dict[str, Any]) -> bool:
        """
        Determine whether self-correction should be attempted.
        Only triggers on FAIL. UNCERTAIN is left as-is (not enough info to correct).
        PASS obviously needs no correction.
        """
        status = validation_result.get("status", "PASS")
        return status == "FAIL"

    def correct(
        self,
        question: str,
        original_answer: str,
        context_str: str,
        validation_result: Dict[str, Any],
        calculation_result: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Attempt to produce a corrected answer by re-prompting the LLM
        with validation feedback.

        Returns:
            {
                "corrected": True/False,
                "corrected_answer": str or None,
                "correction_prompt_used": str,
                "attempts": int,
                "original_answer": str,
            }
        """
        if not self.should_correct(validation_result):
            return {
                "corrected": False,
                "corrected_answer": None,
                "correction_prompt_used": None,
                "attempts": 0,
                "original_answer": original_answer,
            }

        issues = validation_result.get("issues", [])
        if not issues:
            return {
                "corrected": False,
                "corrected_answer": None,
                "correction_prompt_used": None,
                "attempts": 0,
                "original_answer": original_answer,
            }

        # Build the correction feedback
        issue_descriptions = []
        for i, issue in enumerate(issues, 1):
            level = issue.get("level", "unknown")
            detail = issue.get("detail", "No detail provided.")
            issue_descriptions.append(f"{i}. [{level.upper()}] {detail}")

        issues_text = "\n".join(issue_descriptions)

        # Build calculator context if available
        calc_context = ""
        if calculation_result and calculation_result.get("status") == "SUCCESS":
            calc_context = (
                f"\nThe deterministic Python calculator computed:\n"
                f"Operation: {calculation_result.get('operation')}\n"
                f"Result: {calculation_result.get('result')} {calculation_result.get('unit')}\n"
                f"Formula: {calculation_result.get('formula')}\n"
                f"You MUST use this exact numerical result. Do not contradict it.\n"
            )

        correction_prompt = (
            "You are a financial analyst. Your previous answer was flagged by an evidence validator.\n\n"
            f"ORIGINAL QUESTION:\n{question}\n\n"
            f"YOUR PREVIOUS ANSWER:\n{original_answer}\n\n"
            f"VALIDATION ISSUES FOUND:\n{issues_text}\n\n"
            f"INSTRUCTIONS FOR CORRECTION:\n"
            f"- Rewrite your answer to fix the issues listed above.\n"
            f"- Use ONLY the provided context below. Do not invent facts.\n"
            f"- If a numerical claim was wrong, use the calculator result instead.\n"
            f"- If a citation was invalid, remove it or replace with a valid one from the context.\n"
            f"- If a dollar amount was flagged, ensure it matches what the context actually says.\n"
            f"- If the evidence is genuinely insufficient, state: "
            f"\"Insufficient evidence to answer this question.\"\n"
            f"- Do not add claims beyond what the evidence supports.\n"
            f"{calc_context}\n"
            f"CONTEXT:\n{context_str}\n"
        )

        try:
            from orchestration.usage_tracking import tracked_invoke
            invoker = self.llm_gateway.llm
            if getattr(self.llm_gateway, 'provider', None) == 'groq':
                from orchestration.query_analyzer import QueryAnalyzer
                query_type = QueryAnalyzer().analyze(question)['query_type']
                invoker = invoker.bind(max_tokens=self.llm_gateway.answer_token_budget(query_type))
            response = tracked_invoke(invoker, correction_prompt,
                                      provider=getattr(self.llm_gateway, 'provider', None),
                                      model=getattr(self.llm_gateway, 'model', None))
            corrected_text = response.content
            if isinstance(corrected_text, list):
                corrected_text = "".join(
                    block.get("text", "") if isinstance(block, dict) else str(block)
                    for block in corrected_text
                )

            return {
                "corrected": True,
                "corrected_answer": corrected_text,
                "correction_prompt_used": correction_prompt[:500] + "...",  # Truncated for logging
                "attempts": 1,
                "original_answer": original_answer,
            }
        except Exception as e:
            logger.error(f"Self-correction failed: {e}", exc_info=True)
            return {
                "corrected": False,
                "corrected_answer": None,
                "correction_prompt_used": None,
                "attempts": 1,
                "original_answer": original_answer,
                "error": str(e),
            }
