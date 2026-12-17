"""Exercise the API stream adapter without invoking the model or databases."""
import json
import os
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'finance-rag')))
from v1.services.chat_service import ChatService


class StreamEvents(unittest.TestCase):
    def test_distinct_tables_with_identical_headers_keep_both_citations(self):
        service = ChatService.__new__(ChatService)
        service.orchestrator = MagicMock()
        header = '| Financial metric | FY25 | FY26 | ' * 8
        sources = [
            {'chunk_id': 'c1', 'document_id': 'd1', 'content': header + 'Revenue $10',
             'evidence_ids': ['ev_1'], 'page_start': 1, 'metadata': {'source_filename': 'q1.pdf'}},
            {'chunk_id': 'c2', 'document_id': 'd1', 'content': header + 'Revenue $12',
             'evidence_ids': ['ev_2'], 'page_start': 2, 'metadata': {'source_filename': 'q1.pdf'}},
        ]
        self.assertEqual(len(service._format_sources(sources + [sources[0]])), 2)

    def test_progress_tokens_cache_and_completion_survive_adapter(self):
        service = ChatService.__new__(ChatService)
        service.orchestrator = MagicMock()
        events = [
            {'type': 'status', 'message': 'Searching your documents…'},
            {'type': 'metadata', 'cached': True, 'sources': []},
            {'type': 'token', 'token': 'Revenue ₹90 billion'},
            {'type': 'status', 'message': 'Checking figures and sources…'},
            {'type': 'done', 'answer': 'Insufficient evidence', 'sources': [], 'validation_status': 'FAIL',
             'abstained': True, 'abstention': {'abstained': True, 'reason': 'VALIDATION_FAILED'}},
        ]
        service.orchestrator.process_query_stream.return_value = iter(events)
        req = SimpleNamespace(workspace_id='workspace_default', company_id='microsoft', conversation_id='test_stream', message='test')
        received = [json.loads(frame.removeprefix('data: ')) for frame in service.process_chat_stream(req)]
        self.assertEqual([e['type'] for e in received], [e['type'] for e in events])
        self.assertEqual(received[0]['message'], events[0]['message'])
        self.assertTrue(received[1]['cached'])
        self.assertEqual(received[2]['token'], events[2]['token'])
        self.assertEqual(received[-1]['validation_status'], 'FAIL')
        self.assertTrue(received[-1]['abstained'])
        self.assertEqual(received[-1]['abstention_reason'], 'VALIDATION_FAILED')


if __name__ == '__main__':
    unittest.main()
