import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'finance-rag')))

from orchestration.validator import EvidenceValidator


class TestValidator(unittest.TestCase):
    def setUp(self):
        self.validator = EvidenceValidator()
        self.base_sources = [
            {
                "chunk_id": "chunk_1",
                "document_id": "msft_fy26_q4",
                "page": 1,
                "evidence_ids": ["ev_abc123", "ev_def456"],
                "expansion_type": "retrieved",
            }
        ]
        self.base_context = (
            "SOURCE 1 [Directly Retrieved]\n"
            "Evidence IDs: ev_abc123, ev_def456\n"
            "Document: msft_fy26_q4\n"
            "Page: 1\n"
            "Section: Revenue\n"
            "Content:\n"
            "Microsoft Cloud revenue was $59.3 billion in Q4 FY26, "
            "up from $46.7 billion in Q4 FY25. Revenue increased 27%.\n"
        )
        self.base_analysis = {"query_type": "FACTUAL", "requires_calculation": False}
        self.numerical_analysis = {"query_type": "NUMERICAL", "requires_calculation": True}

    # ------------------------------------------------------------------
    # Test 1 — Supported factual claim
    # ------------------------------------------------------------------
    def test_01_supported_factual(self):
        answer = "Microsoft Cloud revenue was $59.3 billion in Q4 FY26."
        res = self.validator.validate(
            question="What was Microsoft Cloud revenue?",
            answer=answer,
            context_str=self.base_context,
            sources=self.base_sources,
            analysis=self.base_analysis,
        )
        self.assertEqual(res["status"], "PASS")

    # ------------------------------------------------------------------
    # Test 2 — Unsupported factual claim
    # ------------------------------------------------------------------
    def test_02_unsupported_factual(self):
        answer = "Microsoft Cloud revenue was $75.0 billion in Q4 FY26."
        res = self.validator.validate(
            question="What was Microsoft Cloud revenue?",
            answer=answer,
            context_str=self.base_context,
            sources=self.base_sources,
            analysis=self.base_analysis,
        )
        # $75.0 is not in the context → evidence grounding should flag it
        self.assertIn(res["status"], ("FAIL", "UNCERTAIN"))

    # ------------------------------------------------------------------
    # Test 3 — Partially supported answer
    # ------------------------------------------------------------------
    def test_03_partially_supported(self):
        answer = (
            "Microsoft Cloud revenue was $59.3 billion [ev_abc123]. "
            "Azure alone contributed $40.2 billion."
        )
        res = self.validator.validate(
            question="What was Microsoft Cloud revenue?",
            answer=answer,
            context_str=self.base_context,
            sources=self.base_sources,
            analysis=self.base_analysis,
        )
        # $40.2 is not in context
        self.assertTrue(len(res["issues"]) > 0)

    # ------------------------------------------------------------------
    # Test 4 — Correct citation
    # ------------------------------------------------------------------
    def test_04_correct_citation(self):
        answer = "Revenue was $59.3 billion [ev_abc123]."
        res = self.validator.validate(
            question="What was revenue?",
            answer=answer,
            context_str=self.base_context,
            sources=self.base_sources,
            analysis=self.base_analysis,
        )
        cit_pass = all(c["status"] == "PASS" for c in res["citation_results"])
        self.assertTrue(cit_pass)

    # ------------------------------------------------------------------
    # Test 5 — Invalid citation
    # ------------------------------------------------------------------
    def test_05_invalid_citation(self):
        answer = "Revenue was $59.3 billion [ev_fake999]."
        res = self.validator.validate(
            question="What was revenue?",
            answer=answer,
            context_str=self.base_context,
            sources=self.base_sources,
            analysis=self.base_analysis,
        )
        cit_fail = any(c["status"] == "FAIL" for c in res["citation_results"])
        self.assertTrue(cit_fail)
        self.assertEqual(res["status"], "FAIL")

    # ------------------------------------------------------------------
    # Test 6 — Correct numerical result
    # ------------------------------------------------------------------
    def test_06_correct_numerical(self):
        calc_result = {
            "status": "SUCCESS",
            "operation": "percentage_change",
            "inputs": {
                "old": {"value_str": "$46.7", "evidence_id": "ev_abc123"},
                "new": {"value_str": "$59.3", "evidence_id": "ev_def456"},
            },
            "normalized_inputs": {"old": 46.7, "new": 59.3},
            "result": 26.9807,
            "unit": "percent",
            "formula": "(new - old) / |old| * 100",
            "evidence_ids": ["ev_abc123", "ev_def456"],
        }
        answer = "Microsoft Cloud revenue increased by approximately 26.98%."
        res = self.validator.validate(
            question="What was the percentage change?",
            answer=answer,
            context_str=self.base_context,
            sources=self.base_sources,
            calculation_result=calc_result,
            analysis=self.numerical_analysis,
        )
        self.assertEqual(res["numerical_validation"]["status"], "PASS")

    # ------------------------------------------------------------------
    # Test 7 — Incorrect numerical result
    # ------------------------------------------------------------------
    def test_07_incorrect_numerical(self):
        calc_result = {
            "status": "SUCCESS",
            "operation": "percentage_change",
            "inputs": {
                "old": {"value_str": "$46.7", "evidence_id": "ev_abc123"},
                "new": {"value_str": "$59.3", "evidence_id": "ev_def456"},
            },
            "normalized_inputs": {"old": 46.7, "new": 59.3},
            "result": 26.9807,
            "unit": "percent",
            "formula": "(new - old) / |old| * 100",
            "evidence_ids": ["ev_abc123", "ev_def456"],
        }
        answer = "Microsoft Cloud revenue increased by 35%."
        res = self.validator.validate(
            question="What was the percentage change?",
            answer=answer,
            context_str=self.base_context,
            sources=self.base_sources,
            calculation_result=calc_result,
            analysis=self.numerical_analysis,
        )
        self.assertEqual(res["numerical_validation"]["status"], "FAIL")
        self.assertEqual(res["status"], "FAIL")

    # ------------------------------------------------------------------
    # Test 8 — Wrong sign
    # ------------------------------------------------------------------
    def test_08_wrong_sign(self):
        calc_result = {
            "status": "SUCCESS",
            "operation": "percentage_change",
            "inputs": {
                "old": {"value_str": "100", "evidence_id": "ev_abc123"},
                "new": {"value_str": "80", "evidence_id": "ev_def456"},
            },
            "normalized_inputs": {"old": 100.0, "new": 80.0},
            "result": -20.0,
            "unit": "percent",
            "formula": "(new - old) / |old| * 100",
            "evidence_ids": ["ev_abc123", "ev_def456"],
        }
        answer = "Revenue increased by 20%."
        res = self.validator.validate(
            question="What was the percentage change?",
            answer=answer,
            context_str=self.base_context,
            sources=self.base_sources,
            calculation_result=calc_result,
            analysis=self.numerical_analysis,
        )
        self.assertEqual(res["status"], "FAIL")

    # ------------------------------------------------------------------
    # Test 9 — Calculator failed but LLM invents a number
    # ------------------------------------------------------------------
    def test_09_calc_failed_but_answer_numerical(self):
        calc_result = {"status": "INSUFFICIENT_INPUTS"}
        answer = "Revenue increased by 18%."
        res = self.validator.validate(
            question="What was the percentage change?",
            answer=answer,
            context_str=self.base_context,
            sources=self.base_sources,
            calculation_result=calc_result,
            analysis=self.numerical_analysis,
        )
        self.assertEqual(res["numerical_validation"]["status"], "FAIL")
        self.assertEqual(res["status"], "FAIL")

    # ------------------------------------------------------------------
    # Test 10 — Correct rounding
    # ------------------------------------------------------------------
    def test_10_correct_rounding(self):
        calc_result = {
            "status": "SUCCESS",
            "operation": "percentage_change",
            "inputs": {
                "old": {"value_str": "$46.7", "evidence_id": "ev_abc123"},
                "new": {"value_str": "$59.3", "evidence_id": "ev_def456"},
            },
            "normalized_inputs": {"old": 46.7, "new": 59.3},
            "result": 26.9807,
            "unit": "percent",
            "formula": "(new - old) / |old| * 100",
            "evidence_ids": ["ev_abc123", "ev_def456"],
        }
        # 27.0% is within 2% relative tolerance of 26.98
        answer = "Revenue grew by 27.0%."
        res = self.validator.validate(
            question="What was the percentage change?",
            answer=answer,
            context_str=self.base_context,
            sources=self.base_sources,
            calculation_result=calc_result,
            analysis=self.numerical_analysis,
        )
        self.assertEqual(res["numerical_validation"]["status"], "PASS")

    # ------------------------------------------------------------------
    # Test 11 — Currency mismatch in evidence grounding
    # ------------------------------------------------------------------
    def test_11_currency_mismatch(self):
        context_eur = (
            "SOURCE 1 [Directly Retrieved]\n"
            "Evidence IDs: ev_eur1\n"
            "Content:\nRevenue was EUR 8.2 billion.\n"
        )
        sources_eur = [{"chunk_id": "c1", "document_id": "d1", "evidence_ids": ["ev_eur1"]}]
        # Answer claims $8.2 billion but evidence says EUR 8.2 billion
        answer = "Revenue was $8.2 billion."
        res = self.validator.validate(
            question="What was revenue?",
            answer=answer,
            context_str=context_eur,
            sources=sources_eur,
            analysis=self.base_analysis,
        )
        # $8.2 is not in context (context has EUR 8.2) → flag it
        self.assertTrue(len(res["issues"]) > 0)

    # ------------------------------------------------------------------
    # Test 12 — Insufficient evidence → UNCERTAIN
    # ------------------------------------------------------------------
    def test_12_insufficient_evidence(self):
        empty_context = "SOURCE 1 [Directly Retrieved]\nContent:\nNo relevant data found.\n"
        empty_sources = [{"chunk_id": "c1", "document_id": "d1", "evidence_ids": ["ev_empty"]}]
        answer = "Revenue grew by 15%."
        res = self.validator.validate(
            question="What was revenue growth?",
            answer=answer,
            context_str=empty_context,
            sources=empty_sources,
            calculation_result=None,
            analysis=self.numerical_analysis,
        )
        self.assertIn(res["status"], ("FAIL", "UNCERTAIN"))

    # ------------------------------------------------------------------
    # Test 13 — Valid abstention
    # ------------------------------------------------------------------
    def test_13_valid_abstention(self):
        answer = "Insufficient evidence to answer this question."
        res = self.validator.validate(
            question="What was revenue growth?",
            answer=answer,
            context_str=self.base_context,
            sources=self.base_sources,
            analysis=self.base_analysis,
        )
        self.assertEqual(res["status"], "PASS")

    # ------------------------------------------------------------------
    # Test 14 — Evidence provenance
    # ------------------------------------------------------------------
    def test_14_evidence_provenance(self):
        calc_result = {
            "status": "SUCCESS",
            "operation": "percentage_change",
            "inputs": {
                "old": {"value_str": "$46.7", "evidence_id": "ev_abc123"},
                "new": {"value_str": "$59.3", "evidence_id": "ev_def456"},
            },
            "normalized_inputs": {"old": 46.7, "new": 59.3},
            "result": 26.9807,
            "unit": "percent",
            "formula": "(new - old) / |old| * 100",
            "evidence_ids": ["ev_abc123", "ev_def456"],
        }
        answer = "Revenue grew by 26.98%."
        res = self.validator.validate(
            question="What was revenue growth?",
            answer=answer,
            context_str=self.base_context,
            sources=self.base_sources,
            calculation_result=calc_result,
            analysis=self.numerical_analysis,
        )
        self.assertIn("ev_abc123", res["validated_evidence_ids"])
        self.assertIn("ev_def456", res["validated_evidence_ids"])

    # ------------------------------------------------------------------
    # Test 15 — Workspace isolation
    # ------------------------------------------------------------------
    def test_15_workspace_isolation(self):
        # Only workspace_default evidence is supplied; ev_other_ws should fail citation
        answer = "Revenue was $59.3 billion [ev_other_ws]."
        res = self.validator.validate(
            question="What was revenue?",
            answer=answer,
            context_str=self.base_context,
            sources=self.base_sources,
            analysis=self.base_analysis,
        )
        cit_fail = any(c["status"] == "FAIL" for c in res["citation_results"])
        self.assertTrue(cit_fail)

    # ------------------------------------------------------------------
    # Test 16 — Company isolation
    # ------------------------------------------------------------------
    def test_16_company_isolation(self):
        # ev_apple is not in supplied sources for microsoft
        answer = "Revenue was $59.3 billion [ev_apple_rev]."
        res = self.validator.validate(
            question="What was revenue?",
            answer=answer,
            context_str=self.base_context,
            sources=self.base_sources,
            analysis=self.base_analysis,
        )
        cit_fail = any(c["status"] == "FAIL" for c in res["citation_results"])
        self.assertTrue(cit_fail)


if __name__ == '__main__':
    unittest.main()
