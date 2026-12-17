import logging
import re
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)


class AbstentionReason:
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    VALIDATION_UNCERTAIN = "VALIDATION_UNCERTAIN"
    RECOVERY_EXHAUSTED = "RECOVERY_EXHAUSTED"
    NUMERICAL_UNCERTAINTY = "NUMERICAL_UNCERTAINTY"
    NONE = "NONE"


class AbstentionPolicy:
    """
    Phase 16 — Abstention Layer.
    
    Determines if the system should abstain from answering based on the 
    final state of the recovery pipeline (Validator -> Self-Correction -> Targeted Retry).
    """

    def __init__(self):
        pass

    def evaluate(
        self,
        retrieved_chunks_count: int,
        final_validation: Dict[str, Any],
        calculation: Optional[Dict[str, Any]] = None,
        original_answer: str = "",
    ) -> Dict[str, Any]:
        """
        Evaluate whether to abstain.
        
        Returns:
            Dict containing abstained flag, reason, and final message.
        """
        # Case D: No sufficient evidence retrieved
        if retrieved_chunks_count == 0:
            return {
                "abstained": True,
                "reason": AbstentionReason.INSUFFICIENT_EVIDENCE,
                "message": "I can't provide a reliable answer because the available evidence does not contain enough information to answer the question reliably.",
                "final_validation_status": "NOT_APPLICABLE",
                "original_answer": original_answer
            }

        status = final_validation.get("status", "PASS")

        # Case E: Numerical query without sufficient numerical inputs
        # (Only if validation ultimately didn't pass, or if it did pass but was an abstention answer)
        if calculation and calculation.get("status") == "INSUFFICIENT_INPUTS":
            # If the validator passed, it might be because the LLM gracefully abstained
            # We enforce abstention if the validation didn't pass with a real answer
            if status != "PASS" or self._is_llm_abstention(original_answer):
                return {
                    "abstained": True,
                    "reason": AbstentionReason.NUMERICAL_UNCERTAINTY,
                    "message": "I can't provide a reliable numerical result because the required inputs could not be established from the available evidence.",
                    "final_validation_status": status,
                    "original_answer": original_answer
                }

        # Case A: Validator PASS
        if status == "PASS":
            # Check if it was an LLM abstention that passed validation
            if self._is_llm_abstention(original_answer):
                return {
                    "abstained": True,
                    "reason": AbstentionReason.INSUFFICIENT_EVIDENCE,
                    "message": "I can't provide a reliable answer because the available evidence does not sufficiently support the requested claim.",
                    "final_validation_status": "PASS",
                    "original_answer": original_answer
                }
            
            return {
                "abstained": False,
                "reason": AbstentionReason.NONE,
                "message": "",
                "final_validation_status": "PASS",
                "original_answer": original_answer
            }

        # Case B: Validator UNCERTAIN
        if status == "UNCERTAIN":
            return {
                "abstained": True,
                "reason": AbstentionReason.VALIDATION_UNCERTAIN,
                "message": "I can't provide a reliable answer because the available evidence was insufficient to establish a reliable answer.",
                "final_validation_status": "UNCERTAIN",
                "original_answer": original_answer
            }

        # Case C: Validator FAIL after recovery
        if status == "FAIL":
            return {
                "abstained": True,
                "reason": AbstentionReason.RECOVERY_EXHAUSTED,
                "message": "I can't provide a reliable answer because the generated answer could not be sufficiently validated against the retrieved evidence.",
                "final_validation_status": "FAIL",
                "original_answer": original_answer
            }

        # Fallback
        return {
            "abstained": False,
            "reason": AbstentionReason.NONE,
            "message": "",
            "final_validation_status": status,
            "original_answer": original_answer
        }

    def _is_llm_abstention(self, text: str) -> bool:
        """Check if the text is an explicit LLM abstention."""
        if not text:
            return False
        text_lower = re.sub(r'\*\*|__', '', text.lower()).strip()
        if any(phrase in text_lower for phrase in (
            'not possible to provide a direct comparison', 'evidence is insufficient to compare',
            'insufficient data to compare', 'insufficient evidence to determine',
        )):
            return True
        if re.search(r'(?m)^\s*insufficient evidence to answer (?:this|the) question[.!]?\s*$', text_lower):
            return True
        # Long explanations can still refuse the question. Restrict generic
        # refusal matching to the opening paragraph rather than hiding every
        # response longer than 200 characters.
        text_lower = text_lower.split('\n\n', 1)[0]
        if re.search(r"\b(?:cannot|can't|unable to)\s+(?:provide\s+(?:a\s+|the\s+)?comparison|compare)\b", text_lower):
            return True

        abstention_phrases = [
            "insufficient evidence",
            "cannot be determined",
            "not enough information",
            "unable to determine",
            "no evidence to answer",
            "cannot answer",
        ]
        return any(phrase in text_lower for phrase in abstention_phrases)
