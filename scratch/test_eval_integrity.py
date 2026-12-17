"""Offline regression checks for evidence selection and evaluation integrity."""
import os
import sys
import unittest
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "finance-rag")))
from orchestration.validator import EvidenceValidator, validate_temporal_alignment
from orchestration.evidence_selection import select_evidence
from eval_artifacts.compute_metrics_v3 import check_fact_present, run_evaluation
import json
import tempfile


class EvaluationIntegrity(unittest.TestCase):
    def test_equivalent_periods_and_wrong_quarter(self):
        for period in ("FY26 Q4", "fy26_q4", "Q4 FY2026"):
            self.assertEqual(validate_temporal_alignment("Q4 FY26", [{"content": period}]), "PASS")
        self.assertEqual(validate_temporal_alignment("Q4 FY26", [{"content": "FY26 Q3"}]), "TEMPORAL_MISMATCH_FAIL")

    def test_all_requested_quarters_required(self):
        result = EvidenceValidator()._validate_fiscal_period_alignment(
            "Compare Q3 FY26 and Q4 FY26", "Revenue increased", "FY26 Q4", [],
            {"fiscal_periods": ["Q3 FY26", "Q4 FY26"], "requires_multi_document": True})
        self.assertEqual(result["status"], "FAIL")

    def test_value_unit_and_period(self):
        spec = {"value_normalized_millions": 90000, "acceptable_values": ["90"], "unit": "USD_millions", "acceptable_periods": ["Q4 FY26"]}
        self.assertTrue(check_fact_present("FY26 Q4 revenue was $90 billion.", spec)[0])
        for text in ("Q4 FY26 revenue was $90 million.", "Q4 FY26 revenue was 90%.", "Q3 FY26 revenue was $90 billion. Q4 FY26 revenue was $80 billion."):
            self.assertFalse(check_fact_present(text, spec)[0])

    def test_graph_does_not_displace_relevant_hybrid(self):
        chunks = [{"chunk_id": "graph", "document_id": "fy25_q1", "content": "unrelated", "retrieval_source": "graph"},
                  {"chunk_id": "hybrid", "document_id": "fy26_q4_earnings", "content": "Windows OEM Devices revenue FY26 Q4"}]
        self.assertEqual(select_evidence(chunks, "Windows OEM Devices revenue Q4 FY26", {"fiscal_periods": ["Q4 FY26"]}, 1)[0]["chunk_id"], "hybrid")

    def test_unanswerable_errors_do_not_inflate_coverage(self):
        with tempfile.TemporaryDirectory() as directory:
            gold = {"queries": {"A": {"question": "known", "answerable": True, "required_facts": [], "gold_evidence": {}}, "B": {"question": "trap", "answerable": False}}}
            gold_path = os.path.join(directory, "gold.json")
            with open(gold_path, "w") as f:
                json.dump(gold, f)
            for qid, answer in (("A", "not available"), ("B", "fabricated answer")):
                with open(os.path.join(directory, qid + ".json"), "w") as f:
                    json.dump({"question_id": qid, "generated_answer": answer}, f)
            self.assertEqual(run_evaluation(directory, gold_path)["coverage"], 0)


if __name__ == "__main__":
    unittest.main()
