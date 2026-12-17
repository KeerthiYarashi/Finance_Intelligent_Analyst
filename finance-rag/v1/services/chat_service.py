import logging
import json
import uuid
import time
from typing import Dict, Any, Iterator

from v1.schemas.chat import ChatRequest, ChatResponse, SourceCitation
from v1.adapters.orchestrator_adapter import get_orchestrator
from v1.utils.company import resolve_company_id, resolve_workspace_id

logger = logging.getLogger(__name__)

class ChatService:
    def __init__(self):
        self.orchestrator = get_orchestrator()

    def _format_sources(self, raw_sources: list) -> list:
        sources = []
        doc_filenames = {}
        seen_source_sigs = set()
        for idx, src in enumerate(raw_sources or []):
            content = src.get("content", "")
            # Distinct financial tables often share long headers. Deduplicate
            # source identity, not a truncated text prefix that can hide values.
            sig = src.get('chunk_id') or (src.get('document_id'), src.get('page_start'),
                                          tuple(src.get('evidence_ids') or []), content)
            if sig in seen_source_sigs:
                continue
            seen_source_sigs.add(sig)

            doc_id = src.get("document_id", "")
            meta = src.get("metadata") or {}
            source_filename = meta.get("source_filename") or meta.get("source_file")
            if not source_filename and doc_id:
                if doc_id not in doc_filenames:
                    try:
                        doc_rec = self.orchestrator.db.get_document(doc_id)
                        doc_filenames[doc_id] = doc_rec.get("source_file", "") if doc_rec else ""
                    except Exception:
                        doc_filenames[doc_id] = ""
                source_filename = doc_filenames.get(doc_id, "")

            evidence_id = ""
            if src.get("evidence_ids") and len(src["evidence_ids"]) > 0:
                evidence_id = src["evidence_ids"][0]
            elif src.get("chunk_id"):
                evidence_id = src["chunk_id"]
            else:
                evidence_id = f"ev_src_{idx}"

            excerpt = (content[:400] + "...") if len(content) > 400 else content if content else None

            page_val = src.get("page_start") or src.get("page")
            page_int = None
            if page_val is not None and str(page_val).isdigit():
                page_int = int(page_val)

            sources.append(SourceCitation(
                evidence_id=evidence_id,
                document_id=doc_id,
                source_filename=source_filename or doc_id,
                page=page_int,
                section=src.get("section") or "Financial Report",
                evidence_type=src.get("chunk_type", "text"),
                excerpt=excerpt,
                rank=src.get("rank") or (len(sources) + 1)
            ))
        return sources

    def process_chat(self, req: ChatRequest) -> ChatResponse:
        started = time.perf_counter()
        canonical_comp = resolve_company_id(req.company_id)
        canonical_ws = resolve_workspace_id(req.workspace_id)
        logger.info(f"Processing chat for workspace {canonical_ws}, company {canonical_comp} (raw: {req.company_id})")
        conv_id = req.conversation_id or f"conv_{uuid.uuid4().hex[:12]}"

        try:
            result = self.orchestrator.process_query(
                query=req.message,
                workspace_id=canonical_ws,
                company_id=canonical_comp,
                conversation_id=conv_id,
                final_top_k=4,
                mmr_enabled=True,
                mmr_lambda=0.6,
                generation_mode=getattr(req, 'generation_mode', None),
            )
            
            sources = self._format_sources(result.get("sources", []))
            val_status = result.get("validation", {}).get("status", "NOT_APPLICABLE")

            return ChatResponse(
                answer=result.get("answer", ""),
                conversation_id=result.get("conversation_id") or conv_id,
                message_id=result.get("message_id"),
                status="success" if not result.get("error") else "error",
                abstained=result.get("abstained", False),
                abstention_reason=result.get("abstention", {}).get("reason") if result.get("abstention") else None,
                validation_status=val_status,
                sources=sources,
                calculations=result.get("calculation"),
                latency_ms=(time.perf_counter() - started) * 1000,
                cag=result.get('cag'),
                workflow=result.get('workflow'),
                usage=result.get('usage'),
            )

        except Exception as e:
            logger.error(f"Chat service error: {e}", exc_info=True)
            raise e

    def process_chat_stream(self, req: ChatRequest) -> Iterator[str]:
        """
        Yields Server-Sent Events (SSE) data strings in real-time.
        """
        started = time.perf_counter()
        canonical_comp = resolve_company_id(req.company_id)
        canonical_ws = resolve_workspace_id(req.workspace_id)
        logger.info(f"Processing streaming chat for workspace {canonical_ws}, company {canonical_comp} (raw: {req.company_id})")
        conv_id = req.conversation_id or f"conv_{uuid.uuid4().hex[:12]}"

        try:
            for event in self.orchestrator.process_query_stream(
                query=req.message,
                workspace_id=canonical_ws,
                company_id=canonical_comp,
                conversation_id=conv_id,
                final_top_k=4,
                mmr_enabled=True,
                mmr_lambda=0.6,
                generation_mode=getattr(req, 'generation_mode', None),
            ):
                ev_type = event.get("type")
                if ev_type == "status":
                    yield f"data: {json.dumps({'type': 'status', 'message': event.get('message', 'Working…')})}\n\n"
                elif ev_type == "metadata":
                    sources = self._format_sources(event.get("sources", []))
                    payload = {
                        "type": "metadata",
                        "conversation_id": event.get("conversation_id") or conv_id,
                        "sources": [s.model_dump() for s in sources],
                        "calculations": event.get("calculation"),
                        "cached": bool(event.get("cached", False)),
                        "cag": event.get('cag'),
                        "workflow": event.get('workflow'),
                        "usage": event.get('usage'),
                    }
                    yield f"data: {json.dumps(payload)}\n\n"

                elif ev_type == "token":
                    payload = {
                        "type": "token",
                        "token": event.get("token", "")
                    }
                    yield f"data: {json.dumps(payload)}\n\n"

                elif ev_type == "done":
                    sources = self._format_sources(event.get("sources", []))
                    payload = {
                        "type": "done",
                        "status": "success",
                        "abstained": bool(event.get('abstained') or (event.get('abstention') or {}).get('abstained')),
                        "abstention_reason": (event.get('abstention') or {}).get('reason'),
                        "answer": event.get("answer", ""),
                        "conversation_id": event.get("conversation_id") or conv_id,
                        "sources": [s.model_dump() for s in sources],
                        "calculations": event.get("calculation"),
                        "validation_status": event.get("validation_status", "PASS"),
                        "latency_ms": (time.perf_counter() - started) * 1000,
                        "cag": event.get('cag'),
                        "workflow": event.get('workflow'),
                        "usage": event.get('usage'),
                    }
                    yield f"data: {json.dumps(payload)}\n\n"

                elif ev_type == "error":
                    payload = {
                        "type": "error",
                        "message": event.get("message", "An unexpected error occurred."),
                        "usage": event.get('usage')
                    }
                    yield f"data: {json.dumps(payload)}\n\n"

        except Exception as e:
            logger.error(f"Chat stream service error: {e}", exc_info=True)
            yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"
