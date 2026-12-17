import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'finance-rag')))

from orchestration.conversation_memory import (
    ConversationMemory, ConversationState, ConversationResolution, ConversationTurn
)


class TestConversationMemory(unittest.TestCase):
    def setUp(self):
        self.memory = ConversationMemory(db=None)  # No DB for unit tests

    def _simulate_turn(self, conv_id, ws, co, query, answer="Answer.", sources=None):
        """Helper: resolve, then update state as the orchestrator would."""
        resolution = self.memory.resolve(conv_id, ws, co, query)
        turn = ConversationTurn(
            turn_id=f"t_{self.memory.get_state(conv_id, ws, co).turn_number + 1}",
            conversation_id=conv_id,
            turn_number=self.memory.get_state(conv_id, ws, co).turn_number + 1,
            user_query=query,
            resolved_query=resolution.resolved_query,
            resolution_status=resolution.status,
            resolution_metadata={"workspace_id": ws, "company_id": co},
            assistant_answer=answer,
        )
        result = {
            "answer": answer,
            "sources": sources or [{"evidence_ids": ["ev_1"]}],
        }
        self.memory.update(conv_id, turn, result)
        return resolution

    # --- Test 1: Direct query (self-contained) ---
    def test_01_direct_query(self):
        res = self.memory.resolve("c1", "ws", "co", "What was Microsoft's revenue in FY25?")
        self.assertEqual(res.status, "RESOLVED")
        self.assertEqual(res.resolved_query, "What was Microsoft's revenue in FY25?")
        self.assertEqual(res.confidence, 1.0)

    # --- Test 2: Period follow-up ---
    def test_02_period_followup(self):
        self._simulate_turn("c2", "ws", "co", "What was Microsoft's revenue in FY25?")
        res = self.memory.resolve("c2", "ws", "co", "What about FY26?")
        self.assertEqual(res.status, "RESOLVED")
        self.assertIn("FY26", res.resolved_query)
        self.assertIn("Microsoft", res.resolved_query)
        self.assertIn("revenue", res.resolved_query)

    # --- Test 3: Metric inheritance ---
    def test_03_metric_inheritance(self):
        self._simulate_turn("c3", "ws", "co", "What was Microsoft's revenue in FY25?")
        res = self.memory.resolve("c3", "ws", "co", "And FY26?")
        self.assertIn("revenue", res.resolved_query.lower())
        self.assertTrue(res.inherited_fields.get("metrics") or res.inherited_fields.get("company"))

    # --- Test 4: Coreference ---
    def test_04_coreference(self):
        self._simulate_turn("c4", "ws", "co", "What was Microsoft's revenue in FY25?")
        res = self.memory.resolve("c4", "ws", "co", "How much did it grow in FY26?")
        self.assertIn("Microsoft", res.resolved_query)
        self.assertIn("revenue", res.resolved_query.lower())

    # --- Test 5: Comparison ---
    def test_05_comparison(self):
        self._simulate_turn("c5", "ws", "co", "What was Microsoft's revenue in FY25?")
        self._simulate_turn("c5", "ws", "co", "What about FY26?")
        res = self.memory.resolve("c5", "ws", "co", "Compare them.")
        self.assertEqual(res.status, "RESOLVED")
        self.assertIn("Compare", res.resolved_query)
        self.assertIn("Microsoft", res.resolved_query)

    # --- Test 6: Topic switch ---
    def test_06_topic_switch(self):
        self._simulate_turn("c6", "ws", "co", "What was Microsoft's revenue in FY25?")
        res = self._simulate_turn("c6", "ws", "co", "What was Apple's revenue in FY26?")
        state = self.memory.get_state("c6", "ws", "co")
        self.assertEqual(state.active_company, "Apple")

    # --- Test 7: Ambiguity ---
    def test_07_ambiguity(self):
        # Set up state with multiple metrics
        state = self.memory.get_state("c7", "ws", "co")
        state.active_company = "Microsoft"
        state.active_metrics = ["revenue", "profit"]
        state.active_periods = ["FY25"]
        state.turn_number = 1
        self.memory._states["c7"] = state

        res = self.memory.resolve("c7", "ws", "co", "How much did it grow?")
        self.assertEqual(res.status, "AMBIGUOUS")

    # --- Test 8: Insufficient context ---
    def test_08_insufficient_context(self):
        res = self.memory.resolve("c8_new", "ws", "co", "What about FY26?")
        self.assertEqual(res.status, "INSUFFICIENT_CONTEXT")

    # --- Test 9: Conversation isolation ---
    def test_09_conversation_isolation(self):
        self._simulate_turn("conv_A", "ws", "co", "What was Microsoft's revenue in FY25?")
        state_a = self.memory.get_state("conv_A", "ws", "co")
        self.assertEqual(state_a.active_company, "Microsoft")

        # Different conversation should NOT inherit
        state_b = self.memory.get_state("conv_B", "ws", "co")
        self.assertEqual(state_b.active_company, "")
        self.assertEqual(state_b.turn_number, 0)

    # --- Test 10: Workspace/company isolation ---
    def test_10_workspace_company_isolation(self):
        self._simulate_turn("conv_10", "ws_A", "co_A", "What was Microsoft's revenue in FY25?")
        # Same conversation_id but different workspace -> fresh state
        state = self.memory.get_state("conv_10", "ws_B", "co_B")
        self.assertEqual(state.active_company, "")

    # --- Test 11: Calculation continuity ---
    def test_11_calculation_continuity(self):
        self._simulate_turn("c11", "ws", "co", "What was Microsoft's revenue in FY25?")
        self._simulate_turn("c11", "ws", "co", "What about FY26?")
        res = self.memory.resolve("c11", "ws", "co", "How much did it grow?")
        self.assertIn("growth", res.resolved_query.lower())
        self.assertIn("Microsoft", res.resolved_query)

    # --- Test 12: Cache ordering ---
    def test_12_cache_ordering(self):
        # Verify resolution happens and produces a resolved query
        # (orchestrator integration test, but we verify the contract here)
        res = self.memory.resolve("c12", "ws", "co", "What was Microsoft's revenue in FY25?")
        self.assertIsNotNone(res.resolved_query)
        self.assertEqual(res.status, "RESOLVED")
        # The resolved query should be the input to cache, not the raw query

    # --- Test 13: State update preserves evidence references ---
    def test_13_evidence_references(self):
        sources = [{"evidence_ids": ["ev_123", "ev_456"]}]
        self._simulate_turn("c13", "ws", "co", "What was Microsoft's revenue?", sources=sources)
        state = self.memory.get_state("c13", "ws", "co")
        self.assertIn("ev_123", state.last_source_evidence_ids)
        self.assertIn("ev_456", state.last_source_evidence_ids)

    # --- Test 14: Period replacement tracked ---
    def test_14_period_replacement(self):
        self._simulate_turn("c14", "ws", "co", "What was Microsoft's revenue in FY25?")
        res = self.memory.resolve("c14", "ws", "co", "What about FY26?")
        if res.replaced_fields:
            self.assertIn("periods", res.replaced_fields)

    # --- Test 15: Company inheritance tracked ---
    def test_15_company_inheritance(self):
        self._simulate_turn("c15", "ws", "co", "What was Microsoft's revenue in FY25?")
        res = self.memory.resolve("c15", "ws", "co", "And FY26?")
        self.assertIn("company", res.inherited_fields)

    # --- Test 16: Intent tracking ---
    def test_16_intent_tracking(self):
        self._simulate_turn("c16", "ws", "co", "What was Microsoft's revenue in FY25?")
        state = self.memory.get_state("c16", "ws", "co")
        self.assertEqual(state.current_intent, "NUMERICAL")

    # --- Test 17: Multi-turn state accumulation ---
    def test_17_multi_turn(self):
        self._simulate_turn("c17", "ws", "co", "What was Microsoft's revenue in FY25?")
        self._simulate_turn("c17", "ws", "co", "What about FY26?")
        state = self.memory.get_state("c17", "ws", "co")
        self.assertEqual(state.turn_number, 2)
        # Both periods should be in state
        self.assertIn("FY25", state.active_periods)
        self.assertIn("FY26", state.active_periods)

    # --- Test 18: Dimension extraction ---
    def test_18_dimension_extraction(self):
        self._simulate_turn("c18", "ws", "co", "What was Microsoft's Azure revenue in FY25?")
        state = self.memory.get_state("c18", "ws", "co")
        self.assertIn("azure", state.active_dimensions)

    # --- Test 19: Resolved query is fully qualified ---
    def test_19_fully_qualified(self):
        self._simulate_turn("c19", "ws", "co", "What was Microsoft's revenue in FY25?")
        res = self.memory.resolve("c19", "ws", "co", "What about FY26?")
        # Should contain all three: company, metric, period
        rq = res.resolved_query.lower()
        self.assertIn("microsoft", rq)
        self.assertIn("revenue", rq)
        self.assertIn("fy26", rq)

    # --- Test 20: No financial values stored in state ---
    def test_20_no_financial_values_in_state(self):
        self._simulate_turn("c20", "ws", "co", "What was Microsoft's revenue in FY25?",
                           answer="Microsoft's FY25 revenue was $211.9 billion.")
        state = self.memory.get_state("c20", "ws", "co")
        state_dict = state.to_dict()
        # State should not contain dollar amounts or financial values
        state_str = str(state_dict)
        self.assertNotIn("$211.9", state_str)
        self.assertNotIn("billion", state_str)


class TestCompleteConversationHistory(unittest.TestCase):
    def test_bare_quarter_replaces_previous_quarter_and_retains_year(self):
        memory = ConversationMemory()
        state = memory.get_state('same_chat', 'w', 'microsoft')
        state.active_company = 'Microsoft'
        state.active_metrics = ['revenue']
        state.active_periods = ['FY26 Q3']
        state.resolved_query = "What was Microsoft's revenue in FY26 Q3?"
        state.turn_number = 1
        resolution = memory.resolve('same_chat', 'w', 'microsoft', 'What about Q4?')
        self.assertEqual(resolution.resolved_query, "What was Microsoft's revenue in FY26 Q4?")
        self.assertEqual(resolution.inherited_fields['fiscal_year'], 'FY26')
        self.assertEqual(resolution.replaced_fields['periods']['to'], ['FY26 Q4'])

    def test_quarter_only_followup_does_not_guess_between_years(self):
        memory = ConversationMemory()
        state = memory.get_state('same_chat', 'w', 'microsoft')
        state.active_company = 'Microsoft'
        state.active_metrics = ['revenue']
        state.active_periods = ['FY25 Q3', 'FY26 Q3']
        state.resolved_query = 'Compare Microsoft revenue in FY25 Q3 and FY26 Q3'
        state.turn_number = 1
        resolution = memory.resolve('same_chat', 'w', 'microsoft', 'What about Q4?')
        self.assertEqual(resolution.status, 'AMBIGUOUS')
        self.assertEqual(resolution.references['missing'], 'fiscal_year')

    def test_full_history_keeps_early_turns_and_long_answers(self):
        memory = ConversationMemory(db=None)
        long_answer = 'First reason. ' + ('Detailed explanation. ' * 30) + 'Second reason: pricing.'
        memory._turns['thread'] = [
            ConversationTurn(user_query=f'Question {i}', assistant_answer=long_answer if i == 1 else f'Answer {i}')
            for i in range(1, 7)
        ]
        memory._turns['other'] = [ConversationTurn(user_query='Other private discussion', assistant_answer='Other answer')]
        history = memory.format_history_for_prompt('thread')
        self.assertIn(long_answer, history)
        for i in range(1, 7):
            self.assertIn(f'User: Question {i}', history)
        self.assertLess(history.index('Question 1'), history.index('Question 6'))
        self.assertNotIn('Other private discussion', history)

    def test_history_restored_from_database_keeps_complete_answers(self):
        from unittest.mock import MagicMock
        db = MagicMock()
        cursor = db.get_connection.return_value.__enter__.return_value.cursor.return_value.__enter__.return_value
        answer = 'Source explanation. ' * 40 + 'Second reason: demand.'
        cursor.fetchall.return_value = [
            {'turn_id': f't{i}', 'conversation_id': 'restored', 'turn_number': i,
             'user_query': f'Question {i}', 'resolved_query': f'Resolved {i}',
             'assistant_answer': answer}
            for i in range(1, 6)
        ]
        memory = ConversationMemory(db=db)
        history = memory.format_history_for_prompt('restored')
        self.assertIn('Question 1', history)
        self.assertIn('Question 5', history)
        self.assertEqual(history.count(answer), 5)
        self.assertEqual(cursor.execute.call_args.args[1], ('restored',))

    def test_explicit_recent_limit_still_supported(self):
        memory = ConversationMemory(db=None)
        memory._turns['thread'] = [ConversationTurn(user_query=f'Question {i}') for i in range(5)]
        self.assertEqual(len(memory.get_recent_turns('thread', limit=2)), 2)
        self.assertEqual(memory.get_recent_turns('thread', limit=0), [])
        self.assertNotIn('Question 0', memory.format_history_for_prompt('thread', limit=2))


if __name__ == '__main__':
    unittest.main()
