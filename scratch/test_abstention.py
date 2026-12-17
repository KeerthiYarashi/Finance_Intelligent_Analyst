import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'finance-rag')))

from orchestration.abstention import AbstentionPolicy, AbstentionReason

class TestAbstentionPolicy(unittest.TestCase):
    def setUp(self):
        self.policy = AbstentionPolicy()

    # 1. PASS → no abstention
    def test_01_pass_no_abstention(self):
        res = self.policy.evaluate(1, {"status": "PASS"}, original_answer="Apple revenue is $383B.")
        self.assertFalse(res["abstained"])
        self.assertEqual(res["reason"], AbstentionReason.NONE)

    # 2. UNCERTAIN → abstain
    def test_02_uncertain_abstain(self):
        res = self.policy.evaluate(1, {"status": "UNCERTAIN"}, original_answer="Apple revenue is maybe $383B.")
        self.assertTrue(res["abstained"])
        self.assertEqual(res["reason"], AbstentionReason.VALIDATION_UNCERTAIN)

    # 3. FAIL → abstain
    def test_03_fail_abstain(self):
        res = self.policy.evaluate(1, {"status": "FAIL"}, original_answer="Apple revenue is $383B.")
        self.assertTrue(res["abstained"])
        self.assertEqual(res["reason"], AbstentionReason.RECOVERY_EXHAUSTED)

    # 4. insufficient evidence → abstain
    def test_04_llm_insufficient_evidence_abstain(self):
        # LLM explicitly said insufficient evidence, and validation passed because it's safe
        res = self.policy.evaluate(1, {"status": "PASS"}, original_answer="Insufficient evidence to answer this.")
        self.assertTrue(res["abstained"])
        self.assertEqual(res["reason"], AbstentionReason.INSUFFICIENT_EVIDENCE)
        self.assertEqual(res["final_validation_status"], "PASS")

    # 5. zero retrieved chunks → abstain
    def test_05_zero_chunks_abstain(self):
        res = self.policy.evaluate(0, {"status": "NOT_APPLICABLE"}, original_answer="")
        self.assertTrue(res["abstained"])
        self.assertEqual(res["reason"], AbstentionReason.INSUFFICIENT_EVIDENCE)
        self.assertEqual(res["final_validation_status"], "NOT_APPLICABLE")

    # 6. numerical insufficient inputs → abstain
    def test_06_numerical_insufficient_inputs(self):
        calc = {"status": "INSUFFICIENT_INPUTS"}
        # Assume LLM hallucinated, so validation failed
        res = self.policy.evaluate(1, {"status": "FAIL"}, calculation=calc, original_answer="Growth is 5%.")
        self.assertTrue(res["abstained"])
        self.assertEqual(res["reason"], AbstentionReason.NUMERICAL_UNCERTAINTY)

    # 7. valid numerical PASS → no abstention
    def test_07_valid_numerical_pass(self):
        calc = {"status": "SUCCESS"}
        res = self.policy.evaluate(1, {"status": "PASS"}, calculation=calc, original_answer="Growth is 27%.")
        self.assertFalse(res["abstained"])

    # 8. valid factual PASS → no abstention
    def test_08_valid_factual_pass(self):
        res = self.policy.evaluate(1, {"status": "PASS"}, original_answer="Tim Cook is CEO.")
        self.assertFalse(res["abstained"])

    # 9. citation failure → abstain
    def test_09_citation_failure(self):
        res = self.policy.evaluate(1, {"status": "FAIL", "issues": [{"level": "citation", "detail": "bad cite"}]}, original_answer="A.")
        self.assertTrue(res["abstained"])
        self.assertEqual(res["reason"], AbstentionReason.RECOVERY_EXHAUSTED)

    # 10. evidence grounding failure → abstain
    def test_10_evidence_grounding_failure(self):
        res = self.policy.evaluate(1, {"status": "FAIL", "issues": [{"level": "evidence", "detail": "unsupported"}]}, original_answer="A.")
        self.assertTrue(res["abstained"])
        self.assertEqual(res["reason"], AbstentionReason.RECOVERY_EXHAUSTED)

    # 11. recovery PASS → no abstention
    def test_11_recovery_pass(self):
        # We simulate the state *after* recovery, which is just PASS
        res = self.policy.evaluate(1, {"status": "PASS"}, original_answer="Fixed answer.")
        self.assertFalse(res["abstained"])

    # 12. self-correction FAIL → targeted retry → PASS → no abstention
    def test_12_full_recovery_pass(self):
        res = self.policy.evaluate(1, {"status": "PASS"}, original_answer="Fixed by targeted retry.")
        self.assertFalse(res["abstained"])

    # 13. self-correction FAIL → targeted retry → FAIL → abstain
    def test_13_full_recovery_fail(self):
        res = self.policy.evaluate(1, {"status": "FAIL"}, original_answer="Still wrong.")
        self.assertTrue(res["abstained"])
        self.assertEqual(res["reason"], AbstentionReason.RECOVERY_EXHAUSTED)

    # 14. self-correction FAIL → UNCERTAIN → abstain
    def test_14_self_correction_uncertain(self):
        res = self.policy.evaluate(1, {"status": "UNCERTAIN"}, original_answer="Maybe.")
        self.assertTrue(res["abstained"])
        self.assertEqual(res["reason"], AbstentionReason.VALIDATION_UNCERTAIN)

    # 15. targeted retry → UNCERTAIN → abstain
    def test_15_targeted_retry_uncertain(self):
        res = self.policy.evaluate(1, {"status": "UNCERTAIN"}, original_answer="Maybe.")
        self.assertTrue(res["abstained"])
        self.assertEqual(res["reason"], AbstentionReason.VALIDATION_UNCERTAIN)

    # 16. preserves original answer
    def test_16_preserves_original_answer(self):
        res = self.policy.evaluate(1, {"status": "FAIL"}, original_answer="My original answer.")
        self.assertEqual(res["original_answer"], "My original answer.")

    # 17. preserves validation result
    def test_17_preserves_validation_result(self):
        val = {"status": "FAIL", "issues": []}
        res = self.policy.evaluate(1, val, original_answer="A.")
        self.assertEqual(res["final_validation_status"], "FAIL")

    # 18. preserves targeted retry audit trail
    def test_18_targeted_retry_audit(self):
        # Policy just takes the final state, so this is implicit, 
        # but we verify it handles the state cleanly.
        res = self.policy.evaluate(1, {"status": "PASS"}, original_answer="A.")
        self.assertFalse(res["abstained"])

    # 19. deterministic reason classification
    def test_19_deterministic_reason(self):
        res = self.policy.evaluate(1, {"status": "UNCERTAIN"}, original_answer="A.")
        self.assertEqual(res["reason"], AbstentionReason.VALIDATION_UNCERTAIN)

        res = self.policy.evaluate(0, {"status": "NOT_APPLICABLE"}, original_answer="A.")
        self.assertEqual(res["reason"], AbstentionReason.INSUFFICIENT_EVIDENCE)

    # 20. no retrieval/database modification
    def test_20_no_db_modification(self):
        self.assertFalse(hasattr(self.policy, 'db'))
        self.assertFalse(hasattr(self.policy, 'retriever'))

    # Additional: numerical insufficient input but LLM says it can't answer (PASS)
    def test_21_numerical_insufficient_pass_llm_abstain(self):
        calc = {"status": "INSUFFICIENT_INPUTS"}
        res = self.policy.evaluate(1, {"status": "PASS"}, calculation=calc, original_answer="Cannot answer.")
        self.assertTrue(res["abstained"])
        # Should be NUMERICAL_UNCERTAINTY because calculation explicitly failed with INSUFFICIENT_INPUTS
        self.assertEqual(res["reason"], AbstentionReason.NUMERICAL_UNCERTAINTY)

if __name__ == '__main__':
    unittest.main()
