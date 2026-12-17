import os
import sys
import unittest
import json
from unittest.mock import MagicMock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'finance-rag')))

from orchestration.context_expansion import ContextExpander

class TestContextExpansion(unittest.TestCase):
    def setUp(self):
        self.mock_db = MagicMock()
        self.expander = ContextExpander(self.mock_db)
        
        # Test Data
        self.ws_id = "workspace_default"
        self.co_id = "microsoft"
        self.doc_id = "msft_fy26_q2_investor"
        
        self.evidence_db = {
            "ev_parent": {
                "evidence_id": "ev_parent", "document_id": self.doc_id, "workspace_id": self.ws_id, "company_id": self.co_id,
                "content": "Parent Content", "parent_evidence_id": None
            },
            "ev_child": {
                "evidence_id": "ev_child", "document_id": self.doc_id, "workspace_id": self.ws_id, "company_id": self.co_id,
                "content": "Child Content", "parent_evidence_id": "ev_parent",
                "previous_evidence_id": "ev_prev", "next_evidence_id": "ev_next"
            },
            "ev_prev": {
                "evidence_id": "ev_prev", "document_id": self.doc_id, "workspace_id": self.ws_id, "company_id": self.co_id,
                "content": "Prev Content"
            },
            "ev_next": {
                "evidence_id": "ev_next", "document_id": self.doc_id, "workspace_id": self.ws_id, "company_id": self.co_id,
                "content": "Next Content"
            },
            "ev_other_doc": {
                "evidence_id": "ev_other_doc", "document_id": "other_doc", "workspace_id": self.ws_id, "company_id": self.co_id,
                "content": "Other Doc Content", "parent_evidence_id": "ev_parent"
            },
            "ev_other_ws": {
                "evidence_id": "ev_other_ws", "document_id": self.doc_id, "workspace_id": "other_ws", "company_id": self.co_id,
                "content": "Other WS Content"
            },
            "ev_child2": {
                "evidence_id": "ev_child2", "document_id": self.doc_id, "workspace_id": self.ws_id, "company_id": self.co_id,
                "content": "Child2 Content", "parent_evidence_id": "ev_parent"
            }
        }
        
        self.chunk_db = {
            "chunk_1": {
                "chunk_id": "chunk_1", "document_id": self.doc_id, "workspace_id": self.ws_id, "company_id": self.co_id,
                "evidence_ids": ["ev_child"], "next_chunk_id": "chunk_2"
            },
            "chunk_2": {
                "chunk_id": "chunk_2", "document_id": self.doc_id, "workspace_id": self.ws_id, "company_id": self.co_id,
                "evidence_ids": ["ev_next"], "previous_chunk_id": "chunk_1"
            },
            "chunk_3": {
                "chunk_id": "chunk_3", "document_id": self.doc_id, "workspace_id": self.ws_id, "company_id": self.co_id,
                "evidence_ids": ["ev_child2"], "previous_chunk_id": "chunk_2"
            }
        }

        # Mocking the fetchers
        def mock_get_ev(eid, wid, cid):
            ev = self.evidence_db.get(eid)
            if ev and ev["workspace_id"] == wid and ev["company_id"] == cid:
                return ev
            return None
            
        def mock_get_chunk(chid, wid, cid):
            ch = self.chunk_db.get(chid)
            if ch and ch["workspace_id"] == wid and ch["company_id"] == cid:
                return ch
            return None
            
        self.expander.get_evidence = mock_get_ev
        self.expander.get_chunk = mock_get_chunk

    def test_1_parent_expansion(self):
        retrieved = [self.chunk_db["chunk_1"]]
        res = self.expander.expand(retrieved, mode="parent")
        self.assertEqual(len(res), 2)
        self.assertEqual(res[0]["chunk_id"], "chunk_1")
        self.assertEqual(res[0]["expansion_type"], "retrieved")
        self.assertEqual(res[1]["chunk_id"], "ev_ev_parent")
        self.assertEqual(res[1]["expansion_type"], "parent")
        self.assertIn("parent", res[1]["expansion_sources"])

    def test_2_missing_parent(self):
        retrieved = [self.chunk_db["chunk_2"]] # ev_next has no parent
        res = self.expander.expand(retrieved, mode="parent")
        self.assertEqual(len(res), 1)
        self.assertEqual(res[0]["chunk_id"], "chunk_2")
        self.assertEqual(res[0]["expansion_type"], "retrieved")

    def test_3_neighbor_expansion(self):
        retrieved = [self.chunk_db["chunk_1"]] # ev_child has prev and next
        res = self.expander.expand(retrieved, mode="neighbor")
        self.assertEqual(len(res), 3) # original, prev, next
        sources = {r["chunk_id"]: r["expansion_type"] for r in res}
        self.assertEqual(sources["chunk_1"], "retrieved")
        self.assertEqual(sources["ev_ev_prev"], "neighbor")
        self.assertEqual(sources["ev_ev_next"], "neighbor")

    def test_4_boundary_neighbor(self):
        retrieved = [self.chunk_db["chunk_2"]] # ev_next has no prev/next in this mock
        res = self.expander.expand(retrieved, mode="neighbor")
        self.assertEqual(len(res), 1)

    def test_5_superchunk(self):
        retrieved = [self.chunk_db["chunk_2"]]
        res = self.expander.expand(retrieved, mode="superchunk", superchunk_window=1)
        # Should get chunk_1 (prev)
        self.assertEqual(len(res), 2)
        self.assertEqual(res[1]["chunk_id"], "chunk_1")
        self.assertEqual(res[1]["expansion_type"], "superchunk")

    def test_6_deduplication(self):
        # chunk_1 (ev_child) and chunk_3 (ev_child2) both share ev_parent
        retrieved = [self.chunk_db["chunk_1"], self.chunk_db["chunk_3"]]
        res = self.expander.expand(retrieved, mode="parent")
        self.assertEqual(len(res), 3) # chunk_1, chunk_3, ev_parent
        # Verify ev_parent isn't duplicated
        parent_res = [r for r in res if r["chunk_id"] == "ev_ev_parent"]
        self.assertEqual(len(parent_res), 1)
        # Wait, the deduplication test requires expansion sources to not duplicate
        self.assertEqual(parent_res[0]["expansion_sources"], ["parent"])

    def test_7_traceability(self):
        retrieved = [self.chunk_db["chunk_1"]]
        res = self.expander.expand(retrieved, mode="parent")
        self.assertTrue(all("evidence_ids" in r for r in res))
        self.assertIn("ev_parent", res[1]["evidence_ids"])
        
    def test_8_9_workspace_company_isolation(self):
        # We query with a fake workspace, it shouldn't expand anything because get_evidence checks ws_id
        chunk_fake = self.chunk_db["chunk_1"].copy()
        chunk_fake["workspace_id"] = "fake_ws"
        retrieved = [chunk_fake]
        res = self.expander.expand(retrieved, mode="parent")
        self.assertEqual(len(res), 1) # Only retrieved, parent not fetched

    def test_10_document_isolation(self):
        # ev_other_doc has parent ev_parent but is from other_doc.
        chunk = {
            "chunk_id": "chunk_doc", "document_id": "other_doc", "workspace_id": self.ws_id, "company_id": self.co_id,
            "evidence_ids": ["ev_other_doc"]
        }
        retrieved = [chunk]
        res = self.expander.expand(retrieved, mode="parent")
        # parent ev_parent is in doc 'msft_fy26_q2_investor', so it shouldn't be added!
        self.assertEqual(len(res), 1)
        
    def test_11_disabled_mode(self):
        retrieved = [self.chunk_db["chunk_1"]]
        res = self.expander.expand(retrieved, mode="none")
        self.assertEqual(len(res), 1)
        self.assertEqual(res[0]["expansion_type"], "retrieved")

if __name__ == '__main__':
    unittest.main()
