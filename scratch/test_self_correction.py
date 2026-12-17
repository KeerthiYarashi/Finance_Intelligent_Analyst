import os
import sys
import unittest
from unittest.mock import MagicMock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'finance-rag')))

from orchestration.self_correction import SelfCorrector


class TestSelfCorrector(unittest.TestCase):
    def setUp(self):
        self.mock_gateway = MagicMock()
        self.corrector = SelfCorrector(self.mock_gateway)

        self.base_context = (
            "SOURCE 1\nEvidence IDs: ev_abc123\n"
            "Content:\nMicrosoft Cloud revenue was $59.3 billion.\n"
        )

    # ------------------------------------------------------------------
    # Test 1 — should_correct returns False for PASS
    # ------------------------------------------------------------------
    def test_01_no_correction_on_pass(self):
        val = {"status": "PASS", "issues": []}
        self.assertFalse(self.corrector.should_correct(val))

    # ------------------------------------------------------------------
    # Test 2 — should_correct returns False for UNCERTAIN
    # ------------------------------------------------------------------
    def test_02_no_correction_on_uncertain(self):
        val = {"status": "UNCERTAIN", "issues": []}
        self.assertFalse(self.corrector.should_correct(val))

    # ------------------------------------------------------------------
    # Test 3 — should_correct returns True for FAIL
    # ------------------------------------------------------------------
    def test_03_correction_on_fail(self):
        val = {"status": "FAIL", "issues": [{"level": "numerical", "detail": "wrong"}]}
        self.assertTrue(self.corrector.should_correct(val))

    # ------------------------------------------------------------------
    # Test 4 — correct() returns corrected answer on FAIL
    # ------------------------------------------------------------------
    def test_04_correct_produces_answer(self):
        mock_response = MagicMock()
        mock_response.content = "Revenue was $59.3 billion, growing approximately 27%."
        self.mock_gateway.llm.invoke.return_value = mock_response

        val = {
            "status": "FAIL",
            "issues": [{"level": "numerical", "detail": "Answer says 35% but calculator says 26.98%."}],
        }
        result = self.corrector.correct(
            question="What was the growth?",
            original_answer="Revenue grew by 35%.",
            context_str=self.base_context,
            validation_result=val,
        )
        self.assertTrue(result["corrected"])
        self.assertIsNotNone(result["corrected_answer"])
        self.assertEqual(result["attempts"], 1)
        self.assertEqual(result["original_answer"], "Revenue grew by 35%.")

    # ------------------------------------------------------------------
    # Test 5 — correct() skips when no issues
    # ------------------------------------------------------------------
    def test_05_no_correction_without_issues(self):
        val = {"status": "FAIL", "issues": []}
        result = self.corrector.correct(
            question="Q?",
            original_answer="A.",
            context_str=self.base_context,
            validation_result=val,
        )
        self.assertFalse(result["corrected"])

    # ------------------------------------------------------------------
    # Test 6 — correct() includes calculator context
    # ------------------------------------------------------------------
    def test_06_calculator_context_included(self):
        mock_response = MagicMock()
        mock_response.content = "Corrected answer."
        self.mock_gateway.llm.invoke.return_value = mock_response

        val = {
            "status": "FAIL",
            "issues": [{"level": "numerical", "detail": "Wrong number."}],
        }
        calc = {
            "status": "SUCCESS",
            "operation": "percentage_change",
            "result": 26.98,
            "unit": "percent",
            "formula": "(new - old) / |old| * 100",
        }
        result = self.corrector.correct(
            question="Growth?",
            original_answer="35%.",
            context_str=self.base_context,
            validation_result=val,
            calculation_result=calc,
        )
        self.assertTrue(result["corrected"])
        # Verify the LLM was called and the prompt mentioned the calculator
        call_args = self.mock_gateway.llm.invoke.call_args[0][0]
        self.assertIn("26.98", call_args)
        self.assertIn("percentage_change", call_args)

    # ------------------------------------------------------------------
    # Test 7 — correct() handles LLM exception gracefully
    # ------------------------------------------------------------------
    def test_07_handles_llm_error(self):
        self.mock_gateway.llm.invoke.side_effect = Exception("API error")

        val = {
            "status": "FAIL",
            "issues": [{"level": "citation", "detail": "Invalid citation."}],
        }
        result = self.corrector.correct(
            question="Q?",
            original_answer="A.",
            context_str=self.base_context,
            validation_result=val,
        )
        self.assertFalse(result["corrected"])
        self.assertIn("error", result)

    # ------------------------------------------------------------------
    # Test 8 — correct() preserves original answer
    # ------------------------------------------------------------------
    def test_08_preserves_original(self):
        mock_response = MagicMock()
        mock_response.content = "New answer."
        self.mock_gateway.llm.invoke.return_value = mock_response

        val = {
            "status": "FAIL",
            "issues": [{"level": "evidence", "detail": "Unsupported."}],
        }
        result = self.corrector.correct(
            question="Q?",
            original_answer="Original answer.",
            context_str=self.base_context,
            validation_result=val,
        )
        self.assertEqual(result["original_answer"], "Original answer.")
        self.assertEqual(result["corrected_answer"], "New answer.")

    # ------------------------------------------------------------------
    # Test 9 — correct() handles list content from LLM
    # ------------------------------------------------------------------
    def test_09_handles_list_content(self):
        mock_response = MagicMock()
        mock_response.content = [{"text": "Part 1. "}, {"text": "Part 2."}]
        self.mock_gateway.llm.invoke.return_value = mock_response

        val = {
            "status": "FAIL",
            "issues": [{"level": "evidence", "detail": "Issue."}],
        }
        result = self.corrector.correct(
            question="Q?",
            original_answer="A.",
            context_str=self.base_context,
            validation_result=val,
        )
        self.assertTrue(result["corrected"])
        self.assertEqual(result["corrected_answer"], "Part 1. Part 2.")

    # ------------------------------------------------------------------
    # Test 10 — No retrieval, no DB, no schema change
    # ------------------------------------------------------------------
    def test_10_no_retrieval(self):
        # SelfCorrector should have no db, no retriever, no embedder
        self.assertFalse(hasattr(self.corrector, 'db'))
        self.assertFalse(hasattr(self.corrector, 'retriever'))
        self.assertFalse(hasattr(self.corrector, 'embedder'))


if __name__ == '__main__':
    unittest.main()
