import os
import sys
import unittest
from unittest.mock import MagicMock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'finance-rag')))

from orchestration.targeted_retry import (
    TargetedRetry, FailureClassifier, FailureType
)


class TestFailureClassifier(unittest.TestCase):
    def setUp(self):
        self.clf = FailureClassifier()

    def test_numerical_priority(self):
        val = {"issues": [
            {"level": "numerical", "detail": "wrong"},
            {"level": "citation", "detail": "bad"},
        ]}
        self.assertEqual(self.clf.classify(val), FailureType.NUMERICAL_ERROR)

    def test_citation_only(self):
        val = {"issues": [{"level": "citation", "detail": "invalid"}]}
        self.assertEqual(self.clf.classify(val), FailureType.CITATION_ERROR)

    def test_evidence_only(self):
        val = {"issues": [{"level": "evidence", "detail": "not found"}]}
        self.assertEqual(self.clf.classify(val), FailureType.EVIDENCE_GROUNDING_ERROR)

    def test_no_issues(self):
        val = {"issues": []}
        self.assertEqual(self.clf.classify(val), FailureType.UNCLASSIFIABLE)

    def test_unknown_level(self):
        val = {"issues": [{"level": "something_else", "detail": "?"}]}
        self.assertEqual(self.clf.classify(val), FailureType.OTHER_VALIDATION_FAILURE)


class TestTargetedRetry(unittest.TestCase):
    def setUp(self):
        self.mock_gateway = MagicMock()
        self.retry = TargetedRetry(self.mock_gateway)
        self.context = "SOURCE 1\nEvidence IDs: ev_abc\nContent:\nRevenue $59.3 billion.\n"

    # ---- should_retry ----

    def test_01_no_retry_on_pass(self):
        val = {"status": "PASS", "issues": []}
        self.assertFalse(self.retry.should_retry(val))

    def test_02_no_retry_on_uncertain(self):
        val = {"status": "UNCERTAIN", "issues": [{"level": "evidence", "detail": "?"}]}
        self.assertFalse(self.retry.should_retry(val))

    def test_03_retry_on_fail_numerical(self):
        val = {"status": "FAIL", "issues": [{"level": "numerical", "detail": "wrong"}]}
        self.assertTrue(self.retry.should_retry(val))

    def test_04_no_retry_on_unclassifiable(self):
        val = {"status": "FAIL", "issues": []}
        self.assertFalse(self.retry.should_retry(val))

    # ---- retry execution ----

    def test_05_numerical_retry(self):
        mock_resp = MagicMock()
        mock_resp.content = "Revenue grew by 26.98%."
        self.mock_gateway.llm.invoke.return_value = mock_resp

        val = {"status": "FAIL", "issues": [{"level": "numerical", "detail": "wrong num"}]}
        calc = {"status": "SUCCESS", "operation": "percentage_change", "result": 26.98, "unit": "percent", "formula": "f"}
        result = self.retry.retry("Q?", "35%.", self.context, val, calc)

        self.assertTrue(result["retried"])
        self.assertEqual(result["failure_type"], FailureType.NUMERICAL_ERROR)
        self.assertEqual(result["strategy"], "NumericalRetryStrategy")
        self.assertEqual(result["retry_answer"], "Revenue grew by 26.98%.")
        self.assertEqual(result["attempts"], 1)
        self.assertEqual(result["pre_retry_answer"], "35%.")

    def test_06_citation_retry(self):
        mock_resp = MagicMock()
        mock_resp.content = "Fixed answer."
        self.mock_gateway.llm.invoke.return_value = mock_resp

        val = {"status": "FAIL", "issues": [{"level": "citation", "detail": "bad cite"}]}
        result = self.retry.retry("Q?", "A [ev_bad].", self.context, val)

        self.assertTrue(result["retried"])
        self.assertEqual(result["failure_type"], FailureType.CITATION_ERROR)
        self.assertEqual(result["strategy"], "CitationRetryStrategy")

    def test_07_evidence_grounding_retry(self):
        mock_resp = MagicMock()
        mock_resp.content = "Evidence-grounded answer."
        self.mock_gateway.llm.invoke.return_value = mock_resp

        val = {"status": "FAIL", "issues": [{"level": "evidence", "detail": "not found"}]}
        result = self.retry.retry("Q?", "A.", self.context, val)

        self.assertTrue(result["retried"])
        self.assertEqual(result["failure_type"], FailureType.EVIDENCE_GROUNDING_ERROR)

    def test_08_handles_llm_error(self):
        self.mock_gateway.llm.invoke.side_effect = Exception("timeout")

        val = {"status": "FAIL", "issues": [{"level": "numerical", "detail": "wrong"}]}
        result = self.retry.retry("Q?", "A.", self.context, val)

        self.assertFalse(result["retried"])
        self.assertIn("error", result)
        self.assertEqual(result["attempts"], 1)

    def test_09_preserves_audit_trail(self):
        mock_resp = MagicMock()
        mock_resp.content = "New answer."
        self.mock_gateway.llm.invoke.return_value = mock_resp

        val = {"status": "FAIL", "issues": [{"level": "citation", "detail": "bad"}]}
        result = self.retry.retry("Q?", "Original.", self.context, val)

        self.assertEqual(result["pre_retry_answer"], "Original.")
        self.assertEqual(result["pre_retry_validation"], val)
        self.assertEqual(result["retry_answer"], "New answer.")

    def test_10_no_retry_returns_audit(self):
        val = {"status": "UNCERTAIN", "issues": [{"level": "evidence", "detail": "?"}]}
        result = self.retry.retry("Q?", "A.", self.context, val)

        self.assertFalse(result["retried"])
        self.assertEqual(result["strategy"], "NO_RETRY")
        self.assertEqual(result["attempts"], 0)

    def test_11_handles_list_content(self):
        mock_resp = MagicMock()
        mock_resp.content = [{"text": "Part1. "}, {"text": "Part2."}]
        self.mock_gateway.llm.invoke.return_value = mock_resp

        val = {"status": "FAIL", "issues": [{"level": "numerical", "detail": "wrong"}]}
        result = self.retry.retry("Q?", "A.", self.context, val)

        self.assertTrue(result["retried"])
        self.assertEqual(result["retry_answer"], "Part1. Part2.")

    def test_12_no_retrieval_no_db(self):
        self.assertFalse(hasattr(self.retry, 'db'))
        self.assertFalse(hasattr(self.retry, 'retriever'))
        self.assertFalse(hasattr(self.retry, 'embedder'))


if __name__ == '__main__':
    unittest.main()
