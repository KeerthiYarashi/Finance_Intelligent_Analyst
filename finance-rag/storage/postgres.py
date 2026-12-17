import os
import json
import psycopg
from psycopg.rows import dict_row
from typing import List, Dict, Any, Optional
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

class PostgresStorage:
    def __init__(self, db_url: Optional[str] = None):
        self.db_url = db_url or os.getenv("SUPABASE_DB_URL")
        if not self.db_url:
            raise ValueError("SUPABASE_DB_URL environment variable is missing.")

    def get_connection(self):
        """Returns a new psycopg connection."""
        # Using dict_row to return rows as dictionaries
        return psycopg.connect(self.db_url, row_factory=dict_row)

    def init_schema(self, schema_path: str):
        """Executes the schema SQL file."""
        if not os.path.exists(schema_path):
            raise FileNotFoundError(f"Schema file not found at {schema_path}")
            
        with open(schema_path, "r") as f:
            sql = f.read()
            
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(sql)
            conn.commit()

    def insert_document(self, doc: Dict[str, Any]) -> bool:
        """
        Inserts a document record. Skips if it already exists.
        Returns True if inserted, False if skipped.
        """
        sql = """
        INSERT INTO documents (
            document_id, workspace_id, company_id, source_file, 
            source_type, source_hash, metadata
        ) VALUES (
            %(document_id)s, %(workspace_id)s, %(company_id)s, %(source_file)s, 
            %(source_type)s, %(source_hash)s, %(metadata)s
        ) ON CONFLICT (document_id) DO NOTHING;
        """
        # Serialize metadata to JSON string if it's a dict
        if isinstance(doc.get("metadata", {}), dict):
            doc["metadata"] = json.dumps(doc.get("metadata", {}))

        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, doc)
                inserted = cur.rowcount > 0
            conn.commit()
        return inserted

    def insert_evidence_batch(self, evidence_list: List[Dict[str, Any]]) -> int:
        """
        Bulk inserts Evidence Objects using a transaction.
        Skips existing rows.
        Returns the number of successfully inserted rows.
        """
        sql = """
        INSERT INTO evidence (
            evidence_id, document_id, workspace_id, company_id, page_id,
            source_file, source_type, page, slide_number, section,
            element_type, content, structured_data, caption,
            parent_evidence_id, previous_evidence_id, next_evidence_id,
            image_path, source_bbox, provenance
        ) VALUES (
            %(evidence_id)s, %(document_id)s, %(workspace_id)s, %(company_id)s, %(page_id)s,
            %(source_file)s, %(source_type)s, %(page)s, %(slide_number)s, %(section)s,
            %(element_type)s, %(content)s, %(structured_data)s, %(caption)s,
            %(parent_evidence_id)s, %(previous_evidence_id)s, %(next_evidence_id)s,
            %(image_path)s, %(source_bbox)s, %(provenance)s
        ) ON CONFLICT (evidence_id) DO NOTHING;
        """
        
        inserted_count = 0
        with self.get_connection() as conn:
            # psycopg connects with auto-transaction (BEGIN implicit on first statement)
            try:
                with conn.cursor() as cur:
                    for ev in evidence_list:
                        # Prepare JSONB fields
                        params = ev.copy()
                        for json_field in ["structured_data", "source_bbox", "provenance"]:
                            if params.get(json_field) is not None:
                                params[json_field] = json.dumps(params[json_field])
                        
                        cur.execute(sql, params)
                        inserted_count += cur.rowcount
                conn.commit()
            except Exception as e:
                conn.rollback()
                raise e
                
        return inserted_count

    def insert_evidence(self, evidence: Dict[str, Any]) -> bool:
        """Inserts a single Evidence Object."""
        return self.insert_evidence_batch([evidence]) == 1

    def get_document(self, document_id: str) -> Optional[Dict[str, Any]]:
        sql = "SELECT * FROM documents WHERE document_id = %s;"
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, (document_id,))
                return cur.fetchone()

    def get_evidence(self, evidence_id: str) -> Optional[Dict[str, Any]]:
        sql = "SELECT * FROM evidence WHERE evidence_id = %s;"
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, (evidence_id,))
                return cur.fetchone()

    def count_documents(self) -> int:
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT COUNT(*) as count FROM documents;")
                return cur.fetchone()["count"]

    def count_evidence(self) -> int:
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT COUNT(*) as count FROM evidence;")
                return cur.fetchone()["count"]

    # Phase 7: Retrieval Chunks & Embeddings
    def insert_chunk_batch(self, chunks: List[Dict[str, Any]]) -> int:
        """
        Bulk inserts Retrieval Chunks using a transaction.
        Skips existing rows.
        Returns the number of successfully inserted rows.
        """
        sql = """
        INSERT INTO retrieval_chunks (
            chunk_id, document_id, workspace_id, company_id,
            content, evidence_ids, section, page_start, page_end,
            chunk_type, previous_chunk_id, next_chunk_id, metadata
        ) VALUES (
            %(chunk_id)s, %(document_id)s, %(workspace_id)s, %(company_id)s,
            %(content)s, %(evidence_ids)s, %(section)s, %(page_start)s, %(page_end)s,
            %(chunk_type)s, %(previous_chunk_id)s, %(next_chunk_id)s, %(metadata)s
        ) ON CONFLICT (chunk_id) DO NOTHING;
        """
        
        inserted_count = 0
        with self.get_connection() as conn:
            try:
                with conn.cursor() as cur:
                    for chunk in chunks:
                        params = chunk.copy()
                        for json_field in ["evidence_ids", "metadata"]:
                            if params.get(json_field) is not None:
                                params[json_field] = json.dumps(params[json_field])
                        cur.execute(sql, params)
                        inserted_count += cur.rowcount
                conn.commit()
            except Exception as e:
                conn.rollback()
                raise e
        return inserted_count

    def get_chunks_without_embeddings(self, limit: int = 1000) -> List[Dict[str, Any]]:
        """Fetch chunks that haven't been embedded yet."""
        sql = "SELECT * FROM retrieval_chunks WHERE embedding IS NULL LIMIT %s;"
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, (limit,))
                return cur.fetchall()

    def get_embeddings_for_chunks(self, chunk_ids: List[str]) -> Dict[str, List[float]]:
        """Fetches embeddings for specific chunks."""
        if not chunk_ids:
            return {}
        sql = "SELECT chunk_id, embedding FROM retrieval_chunks WHERE chunk_id = ANY(%s);"
        res = {}
        import json
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, (chunk_ids,))
                for row in cur.fetchall():
                    emb = row['embedding']
                    if emb:
                        if isinstance(emb, str):
                            try:
                                emb = json.loads(emb)
                            except:
                                emb = []
                        res[row['chunk_id']] = emb
        return res

    def update_chunk_embeddings(self, chunk_embeddings: List[tuple]) -> int:
        """
        Updates embeddings for multiple chunks.
        chunk_embeddings is a list of tuples: (chunk_id, embedding_vector)
        """
        sql = "UPDATE retrieval_chunks SET embedding = %s WHERE chunk_id = %s;"
        updated_count = 0
        with self.get_connection() as conn:
            try:
                with conn.cursor() as cur:
                    for chunk_id, embedding in chunk_embeddings:
                        # Format as string representation of array for pgvector, e.g., '[0.1, 0.2, ...]'
                        cur.execute(sql, (f"[{','.join(map(str, embedding))}]", chunk_id))
                        updated_count += cur.rowcount
                conn.commit()
            except Exception as e:
                conn.rollback()
                raise e
        return updated_count

    def search_chunks(self, workspace_id: str, company_id: str, query_embedding: List[float], limit: int = 5, document_ids: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """
        Performs vector similarity search using cosine distance (<=>).
        Limits results to the specific workspace and company, optionally filtered by document_ids.
        Excludes empty or whitespace-only chunks.
        """
        doc_filter = "AND document_id = ANY(%s)" if document_ids else ""
        sql = f"""
        SELECT chunk_id, document_id, workspace_id, company_id, content,
               evidence_ids, section, page_start, page_end, chunk_type, metadata,
               1 - (embedding <=> %s::vector) AS similarity
        FROM retrieval_chunks
        WHERE workspace_id = %s AND company_id = %s AND embedding IS NOT NULL AND length(trim(content)) > 0 {doc_filter}
        ORDER BY embedding <=> %s::vector
        LIMIT %s;
        """
        emb_str = f"[{','.join(map(str, query_embedding))}]"
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                if document_ids:
                    cur.execute(sql, (emb_str, workspace_id, company_id, document_ids, emb_str, limit))
                else:
                    cur.execute(sql, (emb_str, workspace_id, company_id, emb_str, limit))
                return cur.fetchall()

    def get_cag_evidence(self, workspace_id, company_id, document_ids=None):
        """Load complete scoped text/table knowledge, without retrieval or ranking."""
        if document_ids == []:
            return []
        doc_filter = 'AND e.document_id = ANY(%s)' if document_ids is not None else ''
        query = f"""
            SELECT e.evidence_id, e.document_id, e.content, e.element_type,
                   e.page, e.slide_number, e.section, d.source_file, d.source_hash
            FROM evidence e JOIN documents d
              ON d.document_id = e.document_id AND d.workspace_id = e.workspace_id
              AND d.company_id = e.company_id
            WHERE e.workspace_id = %s AND e.company_id = %s
              AND e.element_type IN ('text', 'heading', 'table')
              AND length(trim(e.content)) > 0 {doc_filter}
            ORDER BY e.document_id, COALESCE(e.page, e.slide_number, 0), e.evidence_id
        """
        parameters = [workspace_id, company_id]
        if document_ids is not None:
            parameters.append(document_ids)
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, parameters)
                return cur.fetchall()

    def find_documents_by_filenames(self, workspace_id, company_id, filenames):
        """Exact filename matching, bounded by both workspace and company."""
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT document_id, source_file FROM documents WHERE workspace_id = %s "
                    "AND company_id = %s AND lower(source_file) = ANY(%s)",
                    (workspace_id, company_id, [name.lower() for name in filenames]),
                )
                return cur.fetchall()

    def find_documents_by_periods(self, workspace_id, company_id, periods):
        """Resolve comparison filings without crossing the active tenant scope."""
        from orchestration.fiscal_periods import contains_period
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute('SELECT document_id, source_file FROM documents WHERE workspace_id = %s AND company_id = %s',
                            (workspace_id, company_id))
                documents = cur.fetchall()
        return [d for d in documents if any(contains_period(
            d['source_file'] + ' ' + d['document_id'], period) for period in periods)]

    def get_all_chunks(self, workspace_id: str, company_id: str, document_ids: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """
        Fetches all chunks for a given workspace and company for lexical indexing, optionally filtered by document_ids.
        Excludes empty or whitespace-only chunks.
        """
        doc_filter = "AND document_id = ANY(%s)" if document_ids else ""
        query = f"""
            SELECT chunk_id, document_id, workspace_id, company_id, content, evidence_ids,
                   page_start, page_end, section, chunk_type, previous_chunk_id, next_chunk_id
            FROM retrieval_chunks
            WHERE workspace_id = %s AND company_id = %s AND length(trim(content)) > 0 {doc_filter};
        """
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                if document_ids:
                    cur.execute(query, (workspace_id, company_id, document_ids))
                else:
                    cur.execute(query, (workspace_id, company_id))
                return cur.fetchall()

    def get_chunks_by_evidence_ids(self, workspace_id: str, company_id: str, evidence_ids: List[str]) -> List[Dict[str, Any]]:
        """Fetch chunks that contain any of the given evidence IDs, excluding empty chunks."""
        if not evidence_ids:
            return []
        
        query = """
            SELECT chunk_id, document_id, workspace_id, company_id, content, evidence_ids,
                   page_start, page_end, section, chunk_type, metadata
            FROM retrieval_chunks
            WHERE workspace_id = %s AND company_id = %s
              AND evidence_ids ?| %s
              AND length(trim(content)) > 0;
        """
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, (workspace_id, company_id, evidence_ids))
                return cur.fetchall()

    # Phase 20: Graph Builder Helpers
    def get_all_company_memory(self) -> List[Dict[str, Any]]:
        query = """
            SELECT memory_id, workspace_id, company_id, memory_type, metric, period,
                   value, source_evidence_ids, source_document_ids
            FROM company_memory;
        """
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query)
                return cur.fetchall()
                
    def get_evidence_with_documents(self) -> List[Dict[str, Any]]:
        query = """
            SELECT e.evidence_id, e.workspace_id, e.company_id, e.document_id, e.section,
                   d.source_file, d.source_type
            FROM evidence e
            LEFT JOIN documents d ON e.document_id = d.document_id;
        """
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query)
                return cur.fetchall()

    # Phase 17: Semantic Cache
    def insert_cache_entry(self, entry: Dict[str, Any]) -> bool:
        """Inserts a semantic cache entry."""
        sql = """
        INSERT INTO semantic_cache (
            cache_id, workspace_id, company_id, cache_version, query_text,
            query_embedding, normalized_query, answer, sources, validation,
            calculation, analysis, self_correction, targeted_retry, abstention,
            expires_at
        ) VALUES (
            %(cache_id)s, %(workspace_id)s, %(company_id)s, %(cache_version)s, %(query_text)s,
            %(query_embedding)s, %(normalized_query)s, %(answer)s, %(sources)s, %(validation)s,
            %(calculation)s, %(analysis)s, %(self_correction)s, %(targeted_retry)s, %(abstention)s,
            %(expires_at)s
        ) ON CONFLICT (cache_id) DO NOTHING;
        """
        params = entry.copy()
        
        # Serialize JSONB fields
        json_fields = ["sources", "validation", "calculation", "analysis", "self_correction", "targeted_retry", "abstention"]
        for field in json_fields:
            if params.get(field) is not None:
                params[field] = json.dumps(params[field])
                
        # Format embedding
        if params.get("query_embedding") is not None:
            params["query_embedding"] = f"[{','.join(map(str, params['query_embedding']))}]"
            
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, params)
                inserted = cur.rowcount > 0
            conn.commit()
        return inserted

    def search_semantic_cache(
        self, 
        workspace_id: str, 
        company_id: str, 
        query_embedding: List[float], 
        cache_version: str,
        limit: int = 1
    ) -> List[Dict[str, Any]]:
        """
        Searches the semantic cache using vector similarity.
        Filters by workspace, company, cache_version, and expiration.
        """
        sql = """
        SELECT cache_id, workspace_id, company_id, cache_version, query_text,
               normalized_query, answer, sources, validation, calculation, analysis,
               self_correction, targeted_retry, abstention, created_at, expires_at,
               1 - (query_embedding <=> %s::vector) AS similarity
        FROM semantic_cache
        WHERE workspace_id = %s 
          AND company_id = %s 
          AND cache_version = %s
          AND (expires_at IS NULL OR expires_at > CURRENT_TIMESTAMP)
        ORDER BY query_embedding <=> %s::vector
        LIMIT %s;
        """
        emb_str = f"[{','.join(map(str, query_embedding))}]"
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, (emb_str, workspace_id, company_id, cache_version, emb_str, limit))
                return cur.fetchall()

    def save_visual_evidence(self, vev: Dict[str, Any]) -> None:
        """Phase 22: Save structured visual evidence."""
        query = """
        INSERT INTO visual_evidence (
            visual_evidence_id, evidence_id, document_id, workspace_id, company_id,
            figure_type, title, x_axis, y_axis, units, observations, numeric_values, uncertainties, raw_vlm_output, model, created_at
        ) VALUES (
            %(visual_evidence_id)s, %(evidence_id)s, %(document_id)s, %(workspace_id)s, %(company_id)s,
            %(figure_type)s, %(title)s, %(x_axis)s, %(y_axis)s, %(units)s,
            %(observations)s::jsonb, %(numeric_values)s::jsonb, %(uncertainties)s::jsonb,
            %(raw_vlm_output)s, %(model)s, %(created_at)s
        ) ON CONFLICT (visual_evidence_id) DO NOTHING;
        """
        params = vev.copy()
        params["observations"] = json.dumps(params.get("observations", []))
        params["numeric_values"] = json.dumps(params.get("numeric_values", []))
        params["uncertainties"] = json.dumps(params.get("uncertainties", []))
        
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, params)
            conn.commit()

    def get_visual_evidence(self, evidence_ids: List[str]) -> Dict[str, Dict[str, Any]]:
        """Phase 22: Fetch visual evidence records mapped by evidence_id."""
        if not evidence_ids:
            return {}
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                query = "SELECT * FROM visual_evidence WHERE evidence_id = ANY(%s);"
                cur.execute(query, (evidence_ids,))
                rows = cur.fetchall()
                return {row["evidence_id"]: row for row in rows}
