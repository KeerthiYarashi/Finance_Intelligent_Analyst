import os
import uuid
import logging
import hashlib
from fastapi import UploadFile, HTTPException
from typing import Dict, Any, Optional, List

from v1.adapters.storage_adapter import get_storage
from v1.utils.company import resolve_company_id, resolve_workspace_id
from ingestion.file_router import FileRouter, UnsupportedFormatError
from retrieval.chunker import StructureAwareChunker
from embeddings.embedder import Embedder

logger = logging.getLogger(__name__)

class DocumentService:
    def __init__(self):
        self.storage = get_storage()
        self.file_router = FileRouter()

    def process_upload(self, file: UploadFile, workspace_id: str, company_id: str) -> Dict[str, Any]:
        workspace_id = resolve_workspace_id(workspace_id)
        company_id = resolve_company_id(company_id)
        # Validate format early if possible
        ext = f".{file.filename.split('.')[-1].lower()}" if "." in file.filename else ""
        if ext not in self.file_router.SUPPORTED_EXTENSIONS:
            raise UnsupportedFormatError(f"Extension {ext} not supported")
            
        doc_id = f"doc_{uuid.uuid4().hex[:8]}"
        
        # Save temp file
        temp_dir = os.path.join(os.getcwd(), "data", "temp_uploads")
        os.makedirs(temp_dir, exist_ok=True)
        temp_path = os.path.join(temp_dir, f"{doc_id}_{file.filename}")
        
        # Read file bytes to calculate hash and save
        file_bytes = file.file.read()
        file_hash = hashlib.sha256(file_bytes).hexdigest()

        # Check for duplicate document in the same workspace (hash or filename match)
        existing = self.find_duplicate_document(
            workspace_id=workspace_id,
            company_id=company_id,
            filename=file.filename,
            file_hash=file_hash
        )
        if existing:
            logger.warning(
                f"Duplicate document upload blocked: '{file.filename}' already indexed "
                f"in workspace '{workspace_id}' as {existing['document_id']}."
            )
            return {
                "document_id": existing["document_id"],
                "workspace_id": existing["workspace_id"],
                "company_id": existing["company_id"],
                "status": "ALREADY_INDEXED",
                "filename": existing["filename"],
                "evidence_count": existing["evidence_count"],
                "chunks_count": existing["chunks_count"],
                "is_duplicate": True,
                "message": (
                    f"File '{file.filename}' is already indexed and stored in the database "
                    f"for workspace '{workspace_id}' (Document ID: {existing['document_id']}). "
                    f"Redundant re-indexing was skipped."
                )
            }
        
        with open(temp_path, "wb") as f:
            f.write(file_bytes)
            
        try:
            # 1. Register Document in DB
            doc_record = {
                "document_id": doc_id,
                "workspace_id": workspace_id,
                "company_id": company_id,
                "source_file": file.filename,
                "source_hash": file_hash,
                "source_type": ext.lstrip("."),
                "metadata": {}
            }
            inserted = self.storage.insert_document(doc_record)
            if not inserted:
                # Document deduplication (if identical hash exists, etc. - based on existing DB constraints)
                # Note: insert_document only checks document_id conflict. 
                # Proper deduplication by hash isn't natively enforced by insert_document unless modified.
                pass
            
            # 2. Ingest File to extract Evidence
            evidence_models = self.file_router.ingest_file(
                file_path=temp_path,
                company_id=company_id,
                document_id=doc_id,
                workspace_id=workspace_id
            )
            
            # Convert Pydantic models to dicts
            evidence_list = [ev.model_dump() if hasattr(ev, "model_dump") else ev.dict() for ev in evidence_models]
            
            # 3. Persist Evidence
            if evidence_list:
                ev_inserted = self.storage.insert_evidence_batch(evidence_list)
                logger.info(f"Inserted {ev_inserted} evidence records for {doc_id}")
            else:
                logger.warning(f"No evidence extracted from {doc_id}")

            # 4. Generate Chunks
            chunker = StructureAwareChunker(max_chunk_chars=1200)
            chunks = chunker.process_document(doc_id, evidence_list)
            
            # 5. Persist Chunks
            if chunks:
                chunks_inserted = self.storage.insert_chunk_batch(chunks)
                logger.info(f"Inserted {chunks_inserted} chunks for {doc_id}")
                
                # 6. Generate and update Embeddings
                embedder = Embedder()
                texts = [c["content"] for c in chunks]
                embeddings = embedder.embed_texts(texts)
                
                update_batch = [(chunks[i]["chunk_id"], embeddings[i]) for i in range(len(chunks))]
                emb_updated = self.storage.update_chunk_embeddings(update_batch)
                logger.info(f"Updated {emb_updated} chunk embeddings for {doc_id}")

            try:
                from orchestration.long_term_store import get_long_term_store
                get_long_term_store(self.storage).remember_document(doc_record)
            except Exception:
                logger.warning('Document indexed; long-term catalog will retry on retrieval', exc_info=True)

            return {
                "document_id": doc_id,
                "workspace_id": workspace_id,
                "company_id": company_id,
                "status": "COMPLETED",
                "filename": file.filename,
                "evidence_count": len(evidence_list),
                "chunks_count": len(chunks) if chunks else 0
            }
        except Exception as e:
            logger.error(f"Upload processing failed: {e}")
            raise e
        finally:
            if os.path.exists(temp_path):
                os.remove(temp_path)

    def list_documents(self, workspace_id: str = None, company_id: str = None) -> list:
        sql = """
            SELECT 
                d.document_id,
                d.source_file,
                d.workspace_id,
                d.company_id,
                d.created_at,
                COUNT(DISTINCT e.evidence_id) as evidence_count,
                COUNT(DISTINCT c.chunk_id) as chunk_count
            FROM documents d
            LEFT JOIN evidence e ON d.document_id = e.document_id
            LEFT JOIN retrieval_chunks c ON d.document_id = c.document_id
        """
        clauses = []
        params = []
        if workspace_id:
            canonical_ws = resolve_workspace_id(workspace_id)
            if canonical_ws != workspace_id:
                clauses.append("(d.workspace_id = %s OR d.workspace_id = %s)")
                params.extend([workspace_id, canonical_ws])
            else:
                clauses.append("d.workspace_id = %s")
                params.append(workspace_id)
        if company_id:
            canonical_comp = resolve_company_id(company_id)
            if canonical_comp != company_id:
                clauses.append("(d.company_id = %s OR d.company_id = %s)")
                params.extend([company_id, canonical_comp])
            else:
                clauses.append("d.company_id = %s")
                params.append(company_id)
            
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
            
        sql += " GROUP BY d.document_id, d.source_file, d.workspace_id, d.company_id, d.created_at ORDER BY d.created_at DESC;"
        
        with self.storage.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, tuple(params))
                rows = cur.fetchall()
                results = []
                for r in rows:
                    results.append({
                        "document_id": r["document_id"],
                        "filename": r["source_file"],
                        "workspace_id": r["workspace_id"],
                        "company_id": r["company_id"],
                        "evidence_count": r["evidence_count"],
                        "chunks_count": r["chunk_count"],
                        "created_at": r["created_at"].isoformat() if r["created_at"] else None,
                        "status": "COMPLETED"
                    })
                return results

    def find_duplicate_document(
        self, workspace_id: str, company_id: str, filename: str, file_hash: str
    ) -> Optional[Dict[str, Any]]:
        """
        Detects if an identical file or filename has already been indexed in the workspace.
        Prevents redundant document records, duplicated evidence, and chunk proliferation.
        """
        workspace_id = resolve_workspace_id(workspace_id)
        company_id = resolve_company_id(company_id)
        sql = """
            SELECT 
                d.document_id,
                d.source_file,
                d.workspace_id,
                d.company_id,
                d.source_hash,
                d.created_at,
                COUNT(DISTINCT e.evidence_id) as evidence_count,
                COUNT(DISTINCT c.chunk_id) as chunk_count
            FROM documents d
            LEFT JOIN evidence e ON d.document_id = e.document_id
            LEFT JOIN retrieval_chunks c ON d.document_id = c.document_id
            WHERE d.workspace_id = %s 
              AND (d.source_hash = %s OR LOWER(d.source_file) = LOWER(%s))
            GROUP BY d.document_id, d.source_file, d.workspace_id, d.company_id, d.source_hash, d.created_at
            ORDER BY d.created_at ASC
            LIMIT 1;
        """
        try:
            with self.storage.get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(sql, (workspace_id, file_hash, filename))
                    row = cur.fetchone()
                    if row:
                        return {
                            "document_id": row["document_id"],
                            "filename": row["source_file"],
                            "workspace_id": row["workspace_id"],
                            "company_id": row["company_id"],
                            "evidence_count": row["evidence_count"],
                            "chunks_count": row["chunk_count"],
                            "created_at": row["created_at"].isoformat() if row["created_at"] else None
                        }
        except Exception as e:
            logger.error(f"Error checking duplicate document in DB: {e}")
        return None
