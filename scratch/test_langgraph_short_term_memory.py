"""Real MessagesState/InMemorySaver tests without database or model calls."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'finance-rag'))
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.checkpoint.memory import InMemorySaver
from orchestration.conversation_memory import ConversationTurn
from orchestration.langgraph_memory import LangGraphConversationMemory


class LangGraphShortTermMemoryTests(unittest.TestCase):
    def add_turn(self, memory, query, answer, conversation='chat', workspace='w', company='microsoft', turn_id='t1'):
        resolution = memory.resolve(conversation, workspace, company, query)
        turn = ConversationTurn(turn_id=turn_id, conversation_id=conversation,
            user_query=query, resolved_query=resolution.resolved_query,
            resolution_status=resolution.status,
            resolution_metadata={'workspace_id': workspace, 'company_id': company},
            assistant_answer=answer)
        memory.update(conversation, turn, {'answer': answer, 'sources': []})
        return turn

    def test_real_builtin_checkpointer_retains_messages_and_resolves_q4(self):
        memory = LangGraphConversationMemory()
        self.assertIsInstance(memory.checkpointer, InMemorySaver)
        self.add_turn(memory, "What was Microsoft's revenue in FY26 Q3?", 'FY26 Q3 revenue: $82.9 billion.')
        snapshot = memory.graph.get_state(memory.thread_config('chat', 'w', 'microsoft'))
        self.assertIsInstance(snapshot.values['messages'][0], HumanMessage)
        self.assertIsInstance(snapshot.values['messages'][1], AIMessage)
        self.assertEqual(memory.resolve('chat', 'w', 'microsoft', 'What about Q4?').resolved_query,
                         "What was Microsoft's revenue in FY26 Q4?")
        self.assertIn('$82.9 billion', memory.format_history_for_prompt('chat', workspace_id='w', company_id='microsoft'))

    def test_thread_workspace_and_company_are_isolated(self):
        memory = LangGraphConversationMemory()
        self.add_turn(memory, "Microsoft revenue in FY26 Q3?", 'Private dialogue')
        for conversation, workspace, company in [('other', 'w', 'microsoft'), ('chat', 'other', 'microsoft'), ('chat', 'w', 'other')]:
            self.assertEqual(memory.format_history_for_prompt(conversation, workspace_id=workspace, company_id=company), '')
            self.assertEqual(memory.get_state(conversation, workspace, company).turn_number, 0)

    def test_full_answers_and_all_turns_are_preserved(self):
        memory = LangGraphConversationMemory()
        answer = 'Detailed explanation. ' * 30 + 'Second reason: subscriptions.'
        for i in range(5):
            self.add_turn(memory, f'Microsoft question {i}', answer, turn_id=f't{i}')
        history = memory.format_history_for_prompt('chat', workspace_id='w', company_id='microsoft')
        self.assertEqual(history.count(answer), 5)
        self.assertIn('question 0', history)
        self.assertIn('question 4', history)

    def test_replay_does_not_duplicate_messages_or_context(self):
        memory = LangGraphConversationMemory()
        turn = self.add_turn(memory, 'Microsoft revenue FY26 Q3?', 'Answer')
        memory.update('chat', turn, {'answer': 'Answer', 'sources': []})
        self.assertEqual(memory.get_state('chat', 'w', 'microsoft').turn_number, 1)
        self.assertEqual(len(memory.get_recent_turns('chat', workspace_id='w', company_id='microsoft')), 1)

    def test_memory_is_ram_only_and_can_be_cleared(self):
        memory = LangGraphConversationMemory()
        self.add_turn(memory, 'Microsoft revenue FY26 Q3?', 'Answer')
        fresh_process_memory = LangGraphConversationMemory()
        self.assertEqual(fresh_process_memory.get_state('chat', 'w', 'microsoft').turn_number, 0)
        memory.clear('chat', 'w', 'microsoft')
        self.assertEqual(memory.get_state('chat', 'w', 'microsoft').turn_number, 0)
        self.assertEqual(memory.format_history_for_prompt('chat', workspace_id='w', company_id='microsoft'), '')


if __name__ == '__main__':
    unittest.main()
