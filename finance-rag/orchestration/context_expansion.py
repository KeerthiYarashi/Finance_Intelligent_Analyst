import json
from typing import List, Dict, Any, Set
from storage.postgres import PostgresStorage

class ContextExpander:
    def __init__(self, db: PostgresStorage):
        self.db = db
        self._ev_cache: Dict[str, Any] = {}
        self._chunk_cache: Dict[str, Any] = {}

    def get_evidence(self, evidence_id: str, workspace_id: str, company_id: str) -> Dict[str, Any]:
        cache_key = f"{workspace_id}_{company_id}_{evidence_id}"
        if cache_key in self._ev_cache:
            return self._ev_cache[cache_key]
        sql = "SELECT * FROM evidence WHERE evidence_id = %s AND workspace_id = %s AND company_id = %s;"
        with self.db.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, (evidence_id, workspace_id, company_id))
                row = cur.fetchone()
                self._ev_cache[cache_key] = row
                return row

    def get_evidence_batch(self, evidence_ids: List[str], workspace_id: str, company_id: str) -> Dict[str, Any]:
        missing = [eid for eid in evidence_ids if f"{workspace_id}_{company_id}_{eid}" not in self._ev_cache]
        if missing:
            sql = "SELECT * FROM evidence WHERE evidence_id = ANY(%s) AND workspace_id = %s AND company_id = %s;"
            with self.db.get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(sql, (list(set(missing)), workspace_id, company_id))
                    for row in cur.fetchall():
                        self._ev_cache[f"{workspace_id}_{company_id}_{row['evidence_id']}"] = row
        return {eid: self._ev_cache.get(f"{workspace_id}_{company_id}_{eid}") for eid in evidence_ids}

    def get_chunk(self, chunk_id: str, workspace_id: str, company_id: str) -> Dict[str, Any]:
        cache_key = f"{workspace_id}_{company_id}_{chunk_id}"
        if cache_key in self._chunk_cache:
            return self._chunk_cache[cache_key]
        sql = "SELECT * FROM retrieval_chunks WHERE chunk_id = %s AND workspace_id = %s AND company_id = %s;"
        with self.db.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, (chunk_id, workspace_id, company_id))
                row = cur.fetchone()
                self._chunk_cache[cache_key] = row
                return row

    def expand(self, retrieved_chunks: List[Dict[str, Any]], mode: str = "all", superchunk_window: int = 1) -> List[Dict[str, Any]]:
        """
        mode: "none", "parent", "neighbor", "superchunk", "all"
        """
        if mode == "none" or not retrieved_chunks:
            for c in retrieved_chunks:
                c["expansion_type"] = "retrieved"
                c["expansion_sources"] = ["retrieved"]
            return retrieved_chunks

        unique_chunks = {}
        evidence_to_chunk = {} # Maps evidence_id -> chunk_id for deduplication
        
        # 1. Process retrieved chunks first
        for rank, chunk in enumerate(retrieved_chunks):
            c_id = chunk["chunk_id"]
            if c_id not in unique_chunks:
                c = chunk.copy()
                c["expansion_type"] = "retrieved"
                c["expansion_sources"] = ["retrieved"]
                c["retrieval_rank"] = rank + 1
                unique_chunks[c_id] = c
                
            ev_ids = chunk.get("evidence_ids", [])
            if isinstance(ev_ids, str):
                try: ev_ids = json.loads(ev_ids)
                except: ev_ids = []
            
            for eid in ev_ids:
                evidence_to_chunk[eid] = c_id

        # Prefetch all candidate evidence in a single batch query
        all_eids = list(evidence_to_chunk.keys())
        if all_eids and retrieved_chunks:
            self.get_evidence_batch(all_eids, retrieved_chunks[0]["workspace_id"], retrieved_chunks[0]["company_id"])

        # 2. Expand for each retrieved chunk
        for chunk in retrieved_chunks:
            orig_cid = chunk["chunk_id"]
            workspace_id = chunk["workspace_id"]
            company_id = chunk["company_id"]
            document_id = chunk["document_id"]
            
            ev_ids = chunk.get("evidence_ids", [])
            if isinstance(ev_ids, str):
                try: ev_ids = json.loads(ev_ids)
                except: ev_ids = []

            # --- PARENT EXPANSION ---
            if mode in ("parent", "all"):
                for eid in ev_ids:
                    ev = self.get_evidence(eid, workspace_id, company_id)
                    if ev and ev.get("parent_evidence_id"):
                        parent_id = ev["parent_evidence_id"]
                        self._add_evidence(parent_id, "parent", orig_cid, workspace_id, company_id, document_id, unique_chunks, evidence_to_chunk)

            # --- NEIGHBOR EXPANSION ---
            if mode in ("neighbor", "all"):
                for eid in ev_ids:
                    ev = self.get_evidence(eid, workspace_id, company_id)
                    if ev:
                        if ev.get("previous_evidence_id"):
                            self._add_evidence(ev["previous_evidence_id"], "neighbor", orig_cid, workspace_id, company_id, document_id, unique_chunks, evidence_to_chunk)
                        if ev.get("next_evidence_id"):
                            self._add_evidence(ev["next_evidence_id"], "neighbor", orig_cid, workspace_id, company_id, document_id, unique_chunks, evidence_to_chunk)

            # --- SUPERCHUNK EXPANSION ---
            if mode in ("superchunk", "all"):
                curr_prev = chunk.get("previous_chunk_id")
                curr_next = chunk.get("next_chunk_id")
                
                # Expand backwards
                for _ in range(superchunk_window):
                    if not curr_prev: break
                    prev_c = self.get_chunk(curr_prev, workspace_id, company_id)
                    if prev_c and prev_c["document_id"] == document_id:
                        self._add_chunk(prev_c, "superchunk", orig_cid, unique_chunks, evidence_to_chunk)
                        curr_prev = prev_c.get("previous_chunk_id")
                    else:
                        break
                        
                # Expand forwards
                for _ in range(superchunk_window):
                    if not curr_next: break
                    next_c = self.get_chunk(curr_next, workspace_id, company_id)
                    if next_c and next_c["document_id"] == document_id:
                        self._add_chunk(next_c, "superchunk", orig_cid, unique_chunks, evidence_to_chunk)
                        curr_next = next_c.get("next_chunk_id")
                    else:
                        break

        # Return list preserving retrieved order, followed by expanded
        final_list = []
        for c in retrieved_chunks:
            final_list.append(unique_chunks[c["chunk_id"]])
        
        for c_id, c in unique_chunks.items():
            if c_id not in [rc["chunk_id"] for rc in retrieved_chunks]:
                final_list.append(c)

        return final_list

    def _add_evidence(self, eid: str, source_type: str, orig_cid: str, workspace_id: str, company_id: str, document_id: str, unique_chunks: dict, evidence_to_chunk: dict):
        if eid in evidence_to_chunk:
            # Already part of a chunk, just update metadata
            cid = evidence_to_chunk[eid]
            if source_type not in unique_chunks[cid]["expansion_sources"]:
                unique_chunks[cid]["expansion_sources"].append(source_type)
            return

        ev = self.get_evidence(eid, workspace_id, company_id)
        if ev and ev["document_id"] == document_id:
            c_id = f"ev_{eid}"
            if c_id in unique_chunks:
                if source_type not in unique_chunks[c_id]["expansion_sources"]:
                    unique_chunks[c_id]["expansion_sources"].append(source_type)
            else:
                chunk_like = {
                    "chunk_id": c_id,
                    "document_id": ev["document_id"],
                    "workspace_id": ev["workspace_id"],
                    "company_id": ev["company_id"],
                    "page_start": ev.get("page"),
                    "section": ev.get("section"),
                    "content": ev["content"],
                    "evidence_ids": [ev["evidence_id"]],
                    "expansion_type": source_type,
                    "expansion_sources": [source_type],
                    "expansion_source_chunk_id": orig_cid
                }
                unique_chunks[c_id] = chunk_like
                evidence_to_chunk[eid] = c_id

    def _add_chunk(self, chunk: dict, source_type: str, orig_cid: str, unique_chunks: dict, evidence_to_chunk: dict):
        c_id = chunk["chunk_id"]
        if c_id in unique_chunks:
            if source_type not in unique_chunks[c_id]["expansion_sources"]:
                unique_chunks[c_id]["expansion_sources"].append(source_type)
            return

        c = chunk.copy()
        c["expansion_type"] = source_type
        c["expansion_sources"] = [source_type]
        c["expansion_source_chunk_id"] = orig_cid
        unique_chunks[c_id] = c
        
        ev_ids = c.get("evidence_ids", [])
        if isinstance(ev_ids, str):
            try: ev_ids = json.loads(ev_ids)
            except: ev_ids = []
        for eid in ev_ids:
            evidence_to_chunk[eid] = c_id
