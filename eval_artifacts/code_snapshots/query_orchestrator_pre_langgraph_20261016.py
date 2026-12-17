import os
import re
from typing import Dict, Any, List
import logging

from orchestration.query_analyzer import QueryAnalyzer
from orchestration.query_rewrite import QueryRewriter
from orchestration.context_builder import ContextBuilder
from orchestration.llm_gateway import LLMGateway
from storage.postgres import PostgresStorage
from embeddings.embedder import Embedder

from retrieval.hybrid_retriever import HybridRetriever
from retrieval.cross_encoder_reranker import CrossEncoderReranker
from orchestration.context_expansion import ContextExpander
from orchestration.calculator import PythonCalculator
from orchestration.validator import EvidenceValidator, validate_temporal_alignment
from orchestration.self_correction import SelfCorrector
from orchestration.targeted_retry import TargetedRetry
from orchestration.abstention import AbstentionPolicy
from orchestration.semantic_cache import SemanticCache
from orchestration.conversation_memory import ConversationMemory, ConversationTurn
from orchestration.company_memory import CompanyMemory
from graph.neo4j_client import Neo4jClient
from graph.graph_retriever import GraphRetriever
from orchestration.mmr import MMRSelector
from orchestration.evidence_selection import select_evidence, ensure_comparison_coverage
from orchestration.document_scope import resolve_document_scope, filter_document_scope, requested_filenames

logger = logging.getLogger(__name__)

class QueryOrchestrator:
    """
    Coordinates the Phase 10 query and reasoning pipeline.
    (Updated in Phase 10 for Cross-Encoder Reranking)
    """
    
    def __init__(self):
        self.analyzer = QueryAnalyzer()
        self.rewriter = QueryRewriter()
        self.context_builder = ContextBuilder()
        self.llm_gateway = LLMGateway()
        
        # Retrieval dependencies
        self.db = PostgresStorage()
        self.embedder = Embedder()
        self.retriever = HybridRetriever(self.db, self.embedder)
        self.use_cross_encoder = os.getenv("USE_CROSS_ENCODER", "false").strip().lower() in {
            "1", "true", "yes", "on"
        }
        self.reranker = CrossEncoderReranker() if self.use_cross_encoder else None
        self.context_expander = ContextExpander(self.db)
        self.calculator = PythonCalculator()
        self.validator = EvidenceValidator()
        self.self_corrector = SelfCorrector(self.llm_gateway)
        self.targeted_retry = TargetedRetry(self.llm_gateway)
        self.abstention_policy = AbstentionPolicy()
        self.semantic_cache = SemanticCache(self.db, self.embedder)
        self.conversation_memory = ConversationMemory(self.db)
        self.company_memory = CompanyMemory(self.db)
        from orchestration.cag_api import GroqCAGEngine
        self._cag_engine = GroqCAGEngine(self.db)
        
        # Phase 20: Graph Retrieval
        self.neo4j = Neo4jClient()
        self.graph_retriever = GraphRetriever(self.neo4j)
        
        # Phase 21: MMR
        self.mmr_selector = MMRSelector()
        
    def process_query(self, query: str, workspace_id: str, company_id: str, conversation_id: str = "", dense_top_k: int = 15, bm25_top_k: int = 15, rrf_top_k: int = 15, final_top_k: int = 4, context_expansion_mode: str = "none", superchunk_window: int = 1, mmr_enabled: bool = False, mmr_lambda: float = 0.5, generation_mode: str = None) -> Dict[str, Any]:
        """
        Full orchestration pipeline for a user query.
        """
        if not query or not query.strip():
            return self._build_error_response("Query cannot be empty.")
            
        try:
            # 0. Conversation Memory Resolution (Phase 18)
            import uuid
            if not conversation_id:
                conversation_id = f"conv_{uuid.uuid4().hex[:12]}"

            resolution = self.conversation_memory.resolve(
                conversation_id=conversation_id,
                workspace_id=workspace_id,
                company_id=company_id,
                query=query,
            )
            effective_query = resolution.resolved_query
            if requested_filenames(query):
                effective_query = query
            logger.info(f"Memory resolution: '{query}' -> '{effective_query}' [{resolution.status}]")
            conversation_history = self.conversation_memory.format_history_for_prompt(conversation_id)

            # 1. Query Analysis
            analysis = self.analyzer.analyze(effective_query)
            scope = resolve_document_scope(self.db, workspace_id, company_id, effective_query)
            if scope:
                analysis['document_ids'] = scope['document_ids']
                if scope['missing']:
                    return self._build_missing_document_response(query, scope['missing'])

            cag_response = self._try_cag(generation_mode, effective_query, workspace_id,
                                         company_id, analysis, conversation_history)
            if cag_response is not None:
                cag_response['conversation_id'] = conversation_id
                self._update_memory(conversation_id, workspace_id, company_id,
                                    query, effective_query, resolution, cag_response)
                return cag_response
            
            # Extension Point: Semantic Cache
            # 1a. Semantic Cache Lookup (Phase 17)
            cache_result = self.semantic_cache.lookup(
                workspace_id=workspace_id,
                company_id=company_id,
                query=effective_query,
                analysis=analysis
            )
            
            if cache_result.get("hit"):
                if scope and (not cache_result['response'].get('sources') or any(
                    s.get('document_id') not in scope['document_ids'] for s in cache_result['response']['sources']
                )):
                    cache_result = {'hit': False}

            if cache_result.get("hit"):
                logger.info("Cache hit. Returning cached validated result.")
                cached_response = dict(cache_result["response"])
                if analysis.get('cag_fallback'):
                    cached_response['cag'] = {'mode': 'rag', 'fallback_reason': analysis['cag_fallback']}
                cached_response["conversation_id"] = conversation_id
                # Update memory with cached result
                if conversation_id and resolution:
                    self._update_memory(conversation_id, workspace_id, company_id,
                                        query, effective_query, resolution, cached_response)
                return cached_response

            # 2. Query Rewrite
            rewritten_query = self.rewriter.rewrite(effective_query)
            
            # Extension Point: Calculator
            if analysis.get("requires_calculation"):
                pass
                
            # Extension Point: VLM Reasoning
            if analysis.get("requires_visual_reasoning"):
                pass

            # Extension Point: Long-Term Company Memory (Phase 19)
            memory_evidence_ids = []
            memory_result = self.company_memory.get_relevant_memory(workspace_id, company_id, effective_query)
            if memory_result.get("hit"):
                for rec in memory_result["records"]:
                    memory_evidence_ids.extend(rec.get("source_evidence_ids", []))
                # Remove duplicates
                memory_evidence_ids = list(set(memory_evidence_ids))
                logger.info(f"Phase 19 Memory provided {len(memory_evidence_ids)} candidate evidence IDs.")

            # 3. Hybrid Retrieval (PGVector + BM25 + RRF)
            # Fetch a larger pool (rrf_top_k) for the reranker
            candidate_chunks = []
            if analysis.get("query_type") != "CONVERSATIONAL":
                hybrid_res = self.retriever.retrieve(
                    query=rewritten_query,
                    workspace_id=workspace_id,
                    company_id=company_id,
                    dense_top_k=dense_top_k,
                    bm25_top_k=bm25_top_k,
                    rrf_top_k=rrf_top_k,
                    document_ids=analysis.get('document_ids'),
                    target_periods=analysis.get('fiscal_periods') or None,
                )
                candidate_chunks = hybrid_res["results"]
            
            # Extension Point: Graph-Assisted Retrieval (Phase 20)
            graph_evidence_ids = []
            graph_candidates = self.graph_retriever.retrieve(
                workspace_id=workspace_id, 
                company_id=company_id, 
                query=effective_query, 
                analysis=analysis, 
                top_k=20
            )
            for gc in graph_candidates:
                graph_evidence_ids.append(gc["evidence_id"])
            graph_evidence_ids = list(set(graph_evidence_ids))
            if graph_evidence_ids:
                logger.info(f"Phase 20 Graph provided {len(graph_evidence_ids)} candidate evidence IDs.")
            
            # 3a. Memory Rehydration
            if memory_evidence_ids:
                memory_chunks = self.db.get_chunks_by_evidence_ids(workspace_id, company_id, memory_evidence_ids)
                # Combine while removing duplicates based on chunk_id
                seen_chunk_ids = {c["chunk_id"] for c in candidate_chunks}
                for mc in memory_chunks:
                    if mc["chunk_id"] not in seen_chunk_ids:
                        mc["retrieval_source"] = "company_memory"
                        candidate_chunks.append(mc)
                        seen_chunk_ids.add(mc["chunk_id"])

            # 3b. Graph Rehydration
            if graph_evidence_ids:
                graph_chunks = self.db.get_chunks_by_evidence_ids(workspace_id, company_id, graph_evidence_ids)
                seen_chunk_ids = {c["chunk_id"] for c in candidate_chunks}
                for gc in graph_chunks:
                    if gc["chunk_id"] not in seen_chunk_ids:
                        gc["retrieval_source"] = "graph"
                        candidate_chunks.append(gc)
                        seen_chunk_ids.add(gc["chunk_id"])
            
            candidate_chunks = filter_document_scope(candidate_chunks, analysis)
            if analysis.get('is_summary') and scope:
                candidate_chunks = self.db.get_all_chunks(workspace_id, company_id, scope['document_ids'])

            # 4. Cross-Encoder Reranking
            ce_top_k = rrf_top_k if mmr_enabled else final_top_k
            if self.use_cross_encoder and self.reranker:
                retrieved_chunks = self.reranker.rerank(
                    query=rewritten_query,
                    candidates=candidate_chunks,
                    top_k=ce_top_k
                )
            else:
                retrieved_chunks = select_evidence(candidate_chunks, effective_query, analysis, ce_top_k)

            target_periods = analysis.get("fiscal_periods") or re.findall(
                r"(?:FY\s*\d{2,4}\s*Q[1-4]|Q[1-4]\s*FY\s*\d{2,4})",
                effective_query.upper(),
            )
            if len(target_periods) == 1:
                temporal_status = validate_temporal_alignment(
                    target_periods[0], retrieved_chunks
                )
                if temporal_status == "TEMPORAL_MISMATCH_FAIL":
                    return self._build_temporal_mismatch_response(
                        query, target_periods[0]
                    )
            
            # Extension Point: MMR Diversification (Phase 21)
            if mmr_enabled and retrieved_chunks:
                # Fetch embeddings for candidates
                chunk_ids = [c["chunk_id"] for c in retrieved_chunks]
                embeddings_dict = self.db.get_embeddings_for_chunks(chunk_ids)
                retrieved_chunks = self.mmr_selector.select(
                    candidates=retrieved_chunks,
                    embeddings=embeddings_dict,
                    k=final_top_k,
                    lambda_value=mmr_lambda
                )
            
            retrieved_chunks = ensure_comparison_coverage(
                self.db, workspace_id, company_id, retrieved_chunks, effective_query, analysis)
            if analysis.get('is_summary'):
                retrieved_chunks = select_evidence(candidate_chunks, effective_query, analysis, max(final_top_k, 8))
            retrieved_chunks = filter_document_scope(retrieved_chunks, analysis)

            # 4. Result Contract Validation / Empty Check
            if not retrieved_chunks and analysis.get("query_type") != "CONVERSATIONAL":
                return self._build_insufficient_evidence_response(query)
                
            # --- CONTEXT EXPANSION (Phase 11) ---
            expanded_chunks = []
            if retrieved_chunks:
                expanded_chunks = self.context_expander.expand(
                    retrieved_chunks,
                    mode=context_expansion_mode,
                    superchunk_window=superchunk_window
                )
            
            # 5. Context Builder
            expanded_chunks = filter_document_scope(expanded_chunks, analysis)
            context_str = self.context_builder.build_context(expanded_chunks)
            
            # 6. LLM Reasoning & Calculator (Phase 12)
            calc_result = None
            q_type = analysis.get("query_type", "FACTUAL")
            if q_type == "NUMERICAL":
                calc_plan = self.llm_gateway.extract_calculation_plan(context_str, rewritten_query)
                if calc_plan and calc_plan.get("operation") != "none":
                    calc_result = self.calculator.calculate(calc_plan)
                    answer = self.llm_gateway.generate_evidence_grounded_answer(
                        context=context_str, 
                        question=rewritten_query,
                        calculation_result=calc_result,
                        conversation_history=conversation_history,
                        query_type=q_type
                    )
                else:
                    answer = self.llm_gateway.generate_evidence_grounded_answer(
                        context=context_str, 
                        question=rewritten_query,
                        conversation_history=conversation_history,
                        query_type=q_type
                    )
            else:
                answer = self.llm_gateway.generate_evidence_grounded_answer(
                    context=context_str, 
                    question=rewritten_query,
                    conversation_history=conversation_history,
                    query_type=q_type
                )
            
            # Map sources for contract
            sources = []
            seen_chunks = set()
            seen_signatures = set()
            for chunk in expanded_chunks:
                cid = chunk["chunk_id"]
                content = chunk.get("content", "").strip()
                sig = " ".join(content[:150].split()).lower()
                if cid not in seen_chunks and (not sig or sig not in seen_signatures):
                    sources.append({
                        "chunk_id": cid,
                        "document_id": chunk["document_id"],
                        "page": chunk.get("page_start", "Unknown"),
                        "page_start": chunk.get("page_start"),
                        "section": chunk.get("section"),
                        "content": chunk.get("content"),
                        "chunk_type": chunk.get("chunk_type", "text"),
                        "metadata": chunk.get("metadata") or {},
                        "evidence_ids": chunk.get("evidence_ids", []),
                        "expansion_type": chunk.get("expansion_type", "retrieved")
                    })
                    seen_chunks.add(cid)
                    if sig:
                        seen_signatures.add(sig)

            # 7. Validation (Phase 13)
            if q_type in ("CONCEPTUAL", "CONVERSATIONAL", "EXPLANATORY"):
                validation_result = {
                    "status": "PASS",
                    "question": query,
                    "citation_results": [],
                    "numerical_validation": {"status": "NOT_APPLICABLE"},
                    "evidence_grounding": "PASS",
                    "issues": [],
                    "validated_evidence_ids": []
                }
            else:
                validation_result = self.validator.validate(
                    question=query,
                    answer=answer,
                    context_str=context_str,
                    sources=sources,
                    calculation_result=calc_result,
                    analysis=analysis,
                )

            # 8. Self-Correction (Phase 14)
            correction_result = None
            final_answer = answer
            final_validation = validation_result

            if self.self_corrector.should_correct(validation_result):
                correction_result = self.self_corrector.correct(
                    question=query,
                    original_answer=answer,
                    context_str=context_str,
                    validation_result=validation_result,
                    calculation_result=calc_result,
                )
                if correction_result.get("corrected") and correction_result.get("corrected_answer"):
                    final_answer = correction_result["corrected_answer"]
                    # Re-validate the corrected answer
                    final_validation = self.validator.validate(
                        question=query,
                        answer=final_answer,
                        context_str=context_str,
                        sources=sources,
                        calculation_result=calc_result,
                        analysis=analysis,
                    )

            # 9. Targeted Retry (Phase 15)
            retry_result = None
            if final_validation.get("status") == "FAIL" and self.targeted_retry.should_retry(final_validation):
                retry_result = self.targeted_retry.retry(
                    question=query,
                    current_answer=final_answer,
                    context_str=context_str,
                    validation_result=final_validation,
                    calculation_result=calc_result,
                )
                if retry_result.get("retried") and retry_result.get("retry_answer"):
                    final_answer = retry_result["retry_answer"]
                    # Re-validate after targeted retry
                    final_validation = self.validator.validate(
                        question=query,
                        answer=final_answer,
                        context_str=context_str,
                        sources=sources,
                        calculation_result=calc_result,
                        analysis=analysis,
                    )

            # 10. Abstention (Phase 16)
            abstention_result = self.abstention_policy.evaluate(
                retrieved_chunks_count=len(sources),
                final_validation=final_validation,
                calculation=calc_result,
                original_answer=final_answer,
            )
            
            is_abstained = abstention_result.get("abstained", False)
            if is_abstained:
                final_answer = abstention_result.get("message", "I can't provide a reliable answer.")

            # Return Structured Result
            res = {
                "answer": final_answer,
                "conversation_id": conversation_id,
                "abstained": is_abstained,
                "sources": sources,
                "query": query,
                "retrieved_chunks": len(sources),
                "analysis": analysis,
                "validation": final_validation,
            }
            if calc_result:
                res["calculation"] = calc_result
            if analysis.get('cag_fallback'):
                res['cag'] = {'mode': 'rag', 'fallback_reason': analysis['cag_fallback']}
            if correction_result:
                res["self_correction"] = correction_result
            if retry_result:
                res["targeted_retry"] = retry_result
            
            res["abstention"] = {
                "abstained": is_abstained,
                "reason": abstention_result.get("reason"),
                "final_validation_status": abstention_result.get("final_validation_status")
            }
            
            # 11. Cache Admission (Phase 17)
            res["cache"] = {"hit": False}
            self.semantic_cache.maybe_store(
                workspace_id=workspace_id,
                company_id=company_id,
                query=effective_query,
                result=res
            )
            
            # 11a. Company Memory Admission (Phase 19)
            # Only admit if validation passed and it's not abstained
            if final_validation.get("status") == "PASS" and not is_abstained:
                self.company_memory.admit(
                    workspace_id=workspace_id,
                    company_id=company_id,
                    query=effective_query,
                    validated_result=res
                )

            # 12. Update Conversation Memory (Phase 18)
            if conversation_id and resolution:
                self._update_memory(conversation_id, workspace_id, company_id,
                                    query, effective_query, resolution, res)
            
            return res
            
        except Exception as e:
            logger.error(f"Orchestration error: {e}", exc_info=True)
            return self._build_error_response(f"An internal error occurred: {str(e)}")

    def _try_cag(self, requested_mode, query, workspace_id, company_id, analysis, history):
        """One CAG implementation shared by both API paths; no semantic answer cache."""
        mode = requested_mode or os.getenv('CAG_MODE', 'rag')
        if mode not in ('rag', 'cag', 'auto'):
            raise ValueError('generation_mode must be rag, cag, or auto.')
        if mode == 'rag' or analysis.get('is_conversational'):
            return None
        from orchestration.cag import CAGUnavailable
        from orchestration.cag_api import GroqCAGEngine
        if not hasattr(self, '_cag_engine'):
            self._cag_engine = GroqCAGEngine(self.db)
        try:
            generated = self._cag_engine.answer(query, workspace_id, company_id, analysis, history)
        except CAGUnavailable as exc:
            logger.info('CAG unavailable: %s', exc)
            if mode == 'auto':
                analysis['cag_fallback'] = str(exc)
                return None
            response = self._build_insufficient_evidence_response(query)
            response['answer'] = str(exc)
            response['analysis'] = analysis
            response['abstention']['reason'] = 'CAG_UNAVAILABLE'
            response['cag'] = {'mode': 'cag', 'available': False, 'reason': str(exc)}
            return response
        validation = self.validator.validate(
            question=query, answer=generated['answer'], context_str=generated['context'],
            sources=generated['sources'], analysis=analysis)
        cited_numbers = {int(number) for number in re.findall(r'\bSOURCE\s+(\d+)\b', generated['answer'], re.I)}
        if any(number < 1 or number > len(generated['sources']) for number in cited_numbers):
            validation['status'] = 'FAIL'
            validation.setdefault('issues', []).append({'level': 'citation', 'severity': 'hard_fail',
                                                       'detail': 'CAG answer cites a SOURCE outside its supplied corpus.'})
        abstention = self.abstention_policy.evaluate(len(generated['sources']), validation,
                                                    original_answer=generated['answer'])
        display_sources = [s for index, s in enumerate(generated['sources'], 1) if index in cited_numbers]
        return {'query': query, 'analysis': analysis, 'answer': abstention['message'] if abstention['abstained'] else generated['answer'],
                'sources': display_sources or generated['sources'], 'retrieved_chunks': 0,
                'validation': validation, 'abstention': abstention, 'abstained': abstention['abstained'],
                'cag': generated['cag']}

    def _build_missing_document_response(self, query, filenames):
        result = self._build_insufficient_evidence_response(query)
        result['answer'] = ('The requested document is not indexed in this workspace and company: '
                            + ', '.join(filenames) + '. Please upload it or check the filename.')
        return result

    def _build_insufficient_evidence_response(self, query: str) -> Dict[str, Any]:
        return {
            "answer": "I can't provide a reliable answer because the available evidence does not contain enough information to answer the question reliably.",
            "abstained": True,
            "sources": [],
            "query": query,
            "retrieved_chunks": 0,
            "analysis": {},
            "validation": {"status": "NOT_APPLICABLE", "issues": []},
            "abstention": {
                "abstained": True,
                "reason": "INSUFFICIENT_EVIDENCE",
                "final_validation_status": "NOT_APPLICABLE"
            }
        }
        
    def _build_temporal_mismatch_response(
        self, query: str, query_period: str
    ) -> Dict[str, Any]:
        response = self._build_insufficient_evidence_response(query)
        response["answer"] = (
            f"Information for {query_period} is not available in the retrieved evidence."
        )
        response["abstention"]["reason"] = "TEMPORAL_MISMATCH"
        response["validation"] = {
            "status": "FAIL",
            "issues": [{"level": "temporal", "reason": "TEMPORAL_MISMATCH"}],
        }
        return response

    def _build_error_response(self, error_msg: str) -> Dict[str, Any]:
        return {
            "answer": f"Error: {error_msg}",
            "sources": [],
            "query": "",
            "retrieved_chunks": 0,
            "error": True
        }

    def _update_memory(self, conversation_id, workspace_id, company_id, raw_query, resolved_query, resolution, result):
        import uuid
        state = self.conversation_memory.get_state(conversation_id, workspace_id, company_id)
        turn = ConversationTurn(
            turn_id=f"turn_{uuid.uuid4().hex[:12]}",
            conversation_id=conversation_id,
            turn_number=state.turn_number + 1,
            user_query=raw_query,
            resolved_query=resolved_query,
            resolution_status=resolution.status,
            resolution_metadata={
                "workspace_id": workspace_id,
                "company_id": company_id,
                **resolution.to_dict()
            },
            assistant_answer=result.get("answer", ""),
            source_evidence_ids=[eid for src in result.get("sources", []) for eid in src.get("evidence_ids", [])],
            calculation=result.get("calculation"),
        )
        self.conversation_memory.update(conversation_id, turn, result)

    def process_query_stream(
        self,
        query: str,
        workspace_id: str,
        company_id: str,
        conversation_id: str = "",
        dense_top_k: int = 15,
        bm25_top_k: int = 15,
        rrf_top_k: int = 15,
        final_top_k: int = 4,
        context_expansion_mode: str = "none",
        superchunk_window: int = 1,
        mmr_enabled: bool = False,
        mmr_lambda: float = 0.5,
        generation_mode: str = None
    ):
        """
        Streaming pipeline yielding dict chunks for real-time Server-Sent Events (SSE).
        """
        if not query or not query.strip():
            yield {"type": "error", "message": "Query cannot be empty."}
            return

        try:
            yield {"type": "status", "message": "Understanding your question…"}
            import uuid
            if not conversation_id:
                conversation_id = f"conv_{uuid.uuid4().hex[:12]}"

            resolution = self.conversation_memory.resolve(
                conversation_id=conversation_id,
                workspace_id=workspace_id,
                company_id=company_id,
                query=query,
            )
            effective_query = resolution.resolved_query
            if requested_filenames(query):
                effective_query = query
            conversation_history = self.conversation_memory.format_history_for_prompt(conversation_id)

            # 1. Query Analysis
            analysis = self.analyzer.analyze(effective_query)
            scope = resolve_document_scope(self.db, workspace_id, company_id, effective_query)
            if scope:
                analysis['document_ids'] = scope['document_ids']
                if scope['missing']:
                    missing = self._build_missing_document_response(query, scope['missing'])
                    yield {'type': 'done', 'answer': missing['answer'], 'sources': [],
                           'conversation_id': conversation_id, 'abstained': True,
                           'abstention': {'abstained': True, 'reason': 'DOCUMENT_NOT_FOUND'},
                           'validation_status': 'NOT_APPLICABLE'}
                    return

            mode = generation_mode or os.getenv('CAG_MODE', 'rag')
            if mode != 'rag':
                yield {'type': 'status', 'message': 'Preparing API document prompt cache…'}
                cag_response = self._try_cag(mode, effective_query, workspace_id,
                                             company_id, analysis, conversation_history)
                if cag_response is not None:
                    self._update_memory(conversation_id, workspace_id, company_id,
                                        query, effective_query, resolution, cag_response)
                    yield {'type': 'metadata', 'sources': cag_response['sources'],
                           'conversation_id': conversation_id, 'cag': cag_response['cag'], 'cached': False}
                    # CAG currently validates the complete answer before displaying it.
                    yield {'type': 'token', 'token': cag_response['answer']}
                    yield {'type': 'done', 'answer': cag_response['answer'],
                           'sources': cag_response['sources'], 'conversation_id': conversation_id,
                           'validation_status': cag_response['validation']['status'],
                           'abstained': cag_response['abstained'], 'abstention': cag_response['abstention'],
                           'cag': cag_response['cag']}
                    return
                yield {'type': 'status', 'message': 'Complete scope exceeds CAG availability; using RAG…'}

            # 1a. Semantic Cache Lookup
            yield {"type": "status", "message": "Checking previous answers…"}
            cache_result = self.semantic_cache.lookup(
                workspace_id=workspace_id,
                company_id=company_id,
                query=effective_query,
                analysis=analysis
            )

            if cache_result.get("hit"):
                if scope and (not cache_result['response'].get('sources') or any(
                    s.get('document_id') not in scope['document_ids'] for s in cache_result['response']['sources']
                )):
                    cache_result = {'hit': False}

            if cache_result.get("hit"):
                logger.info("Cache hit in stream mode.")
                cached = dict(cache_result["response"])
                if analysis.get('cag_fallback'):
                    cached['cag'] = {'mode': 'rag', 'fallback_reason': analysis['cag_fallback']}
                cached["conversation_id"] = conversation_id
                if conversation_id and resolution:
                    self._update_memory(conversation_id, workspace_id, company_id,
                                        query, effective_query, resolution, cached)
                yield {
                    "type": "metadata",
                    "conversation_id": conversation_id,
                    "sources": cached.get("sources", []),
                    "calculation": cached.get("calculation"),
                    "cached": True
                }
                cached_ans = cached.get("answer", "")
                words = cached_ans.split(" ")
                for i, w in enumerate(words):
                    token = w if i == len(words) - 1 else w + " "
                    yield {"type": "token", "token": token}
                yield {
                    "type": "done",
                    "answer": cached_ans,
                    "conversation_id": conversation_id,
                    "sources": cached.get("sources", []),
                    "calculation": cached.get("calculation"),
                    "validation_status": "PASS",
                    "cag": cached.get('cag'),
                }
                return

            # 2. Query Rewrite
            rewritten_query = self.rewriter.rewrite(effective_query)

            yield {"type": "status", "message": "Searching your documents…"}
            # 3. Hybrid Retrieval
            candidate_chunks = []
            if analysis.get("query_type") != "CONVERSATIONAL":
                hybrid_res = self.retriever.retrieve(
                    query=rewritten_query,
                    workspace_id=workspace_id,
                    company_id=company_id,
                    dense_top_k=dense_top_k,
                    bm25_top_k=bm25_top_k,
                    rrf_top_k=rrf_top_k,
                    document_ids=analysis.get('document_ids'),
                    target_periods=analysis.get('fiscal_periods') or None,
                )
                candidate_chunks = hybrid_res["results"]

            candidate_chunks = filter_document_scope(candidate_chunks, analysis)
            if analysis.get('is_summary') and scope:
                candidate_chunks = self.db.get_all_chunks(workspace_id, company_id, scope['document_ids'])

            # Reranking & MMR
            retrieved_chunks = candidate_chunks
            if candidate_chunks:
                ce_top_k = rrf_top_k if mmr_enabled else final_top_k
                if self.use_cross_encoder and self.reranker:
                    retrieved_chunks = self.reranker.rerank(
                        query=rewritten_query,
                        candidates=candidate_chunks,
                        top_k=ce_top_k
                    )
                else:
                    retrieved_chunks = select_evidence(candidate_chunks, effective_query, analysis, ce_top_k)

                target_periods = analysis.get("fiscal_periods") or re.findall(
                    r"(?:FY\s*\d{2,4}\s*Q[1-4]|Q[1-4]\s*FY\s*\d{2,4})",
                    effective_query.upper(),
                )
                if len(target_periods) == 1:
                    temporal_status = validate_temporal_alignment(
                        target_periods[0], retrieved_chunks
                    )
                    if temporal_status == "TEMPORAL_MISMATCH_FAIL":
                        yield {
                            "type": "done",
                            "answer": (
                                f"Information for {target_periods[0]} is not available "
                                "in the retrieved evidence."
                            ),
                            "conversation_id": conversation_id,
                            "sources": [],
                            "validation_status": "FAIL",
                            "abstention": {
                                "abstained": True,
                                "reason": "TEMPORAL_MISMATCH",
                            },
                        }
                        return

                if mmr_enabled and retrieved_chunks:
                    chunk_ids = [c["chunk_id"] for c in retrieved_chunks]
                    embeddings_dict = self.db.get_embeddings_for_chunks(chunk_ids)
                    retrieved_chunks = self.mmr_selector.select(
                        candidates=retrieved_chunks,
                        embeddings=embeddings_dict,
                        k=final_top_k,
                        lambda_value=mmr_lambda
                    )

            retrieved_chunks = ensure_comparison_coverage(
                self.db, workspace_id, company_id, retrieved_chunks, effective_query, analysis)
            if analysis.get('is_summary'):
                retrieved_chunks = select_evidence(candidate_chunks, effective_query, analysis, max(final_top_k, 8))
            retrieved_chunks = filter_document_scope(retrieved_chunks, analysis)
            if not retrieved_chunks and analysis.get("query_type") != "CONVERSATIONAL":
                no_ev = self._build_insufficient_evidence_response(query)
                yield {
                    "type": "metadata",
                    "conversation_id": conversation_id,
                    "sources": [],
                    "calculation": None
                }
                yield {"type": "token", "token": no_ev["answer"]}
                yield {
                    "type": "done",
                    "answer": no_ev["answer"],
                    "conversation_id": conversation_id,
                    "sources": [],
                    "calculation": None,
                    "validation_status": "NOT_APPLICABLE"
                }
                return

            # Context Expansion
            expanded_chunks = []
            if retrieved_chunks:
                expanded_chunks = self.context_expander.expand(
                    retrieved_chunks,
                    mode=context_expansion_mode,
                    superchunk_window=superchunk_window
                )

            expanded_chunks = filter_document_scope(expanded_chunks, analysis)
            context_str = self.context_builder.build_context(expanded_chunks)

            yield {"type": "status", "message": "Preparing evidence and calculations…"}
            # Calculator
            calc_result = None
            q_type = analysis.get("query_type", "FACTUAL")
            if q_type == "NUMERICAL":
                calc_plan = self.llm_gateway.extract_calculation_plan(context_str, rewritten_query)
                if calc_plan and calc_plan.get("operation") != "none":
                    calc_result = self.calculator.calculate(calc_plan)

            # Map sources
            sources = []
            seen_chunks = set()
            seen_signatures = set()
            for chunk in expanded_chunks:
                cid = chunk["chunk_id"]
                content = chunk.get("content", "").strip()
                sig = " ".join(content[:150].split()).lower()
                if cid not in seen_chunks and (not sig or sig not in seen_signatures):
                    sources.append({
                        "chunk_id": cid,
                        "document_id": chunk["document_id"],
                        "page": chunk.get("page_start", "Unknown"),
                        "page_start": chunk.get("page_start"),
                        "section": chunk.get("section"),
                        "content": chunk.get("content"),
                        "chunk_type": chunk.get("chunk_type", "text"),
                        "metadata": chunk.get("metadata") or {},
                        "evidence_ids": chunk.get("evidence_ids", []),
                        "expansion_type": chunk.get("expansion_type", "retrieved")
                    })
                    seen_chunks.add(cid)
                    if sig:
                        seen_signatures.add(sig)

            # Yield metadata before streaming tokens
            yield {
                "type": "metadata",
                "conversation_id": conversation_id,
                "sources": sources,
                "calculation": calc_result
            }

            yield {"type": "status", "message": "Writing your answer…"}
            # Stream LLM tokens
            token_list = []
            for token in self.llm_gateway.stream_evidence_grounded_answer(
                context=context_str,
                question=rewritten_query,
                calculation_result=calc_result,
                conversation_history=conversation_history,
                query_type=q_type
            ):
                token_list.append(token)
                yield {"type": "token", "token": token}

            full_answer = "".join(token_list)

            yield {"type": "status", "message": "Checking figures and sources…"}
            # Post-generation Validation & Memory Admission
            val_status = "PASS"
            if q_type in ("CONCEPTUAL", "CONVERSATIONAL", "EXPLANATORY"):
                final_validation = {"status": "PASS", "issues": []}
            else:
                final_validation = self.validator.validate(
                    question=query,
                    answer=full_answer,
                    context_str=context_str,
                    sources=sources,
                    calculation_result=calc_result,
                    analysis=analysis
                )
                val_status = final_validation.get("status", "PASS")

            abstention = self.abstention_policy.evaluate(
                retrieved_chunks_count=len(sources), final_validation=final_validation,
                calculation=calc_result, original_answer=full_answer,
            )
            if abstention.get('abstained'):
                full_answer = abstention.get('message') or 'The retrieved evidence is insufficient for a reliable answer.'

            res_obj = {
                "answer": full_answer,
                "conversation_id": conversation_id,
                "abstained": bool(abstention.get('abstained')),
                "abstention": abstention,
                "sources": sources,
                "query": query,
                "retrieved_chunks": len(sources),
                "analysis": analysis,
                "validation": final_validation,
                "calculation": calc_result
            }

            self.semantic_cache.maybe_store(workspace_id, company_id, effective_query, res_obj)
            if final_validation.get("status") == "PASS":
                self.company_memory.admit(workspace_id, company_id, effective_query, res_obj)
            if conversation_id and resolution:
                self._update_memory(conversation_id, workspace_id, company_id,
                                    query, effective_query, resolution, res_obj)

            yield {
                "type": "done",
                "answer": full_answer,
                "conversation_id": conversation_id,
                "sources": sources,
                "calculation": calc_result,
                "validation_status": val_status,
                "abstained": res_obj['abstained'],
                "abstention": abstention,
                "cag": {'mode': 'rag', 'fallback_reason': analysis['cag_fallback']} if analysis.get('cag_fallback') else None,
            }

        except Exception as e:
            logger.error(f"Streaming orchestration error: {e}", exc_info=True)
            yield {"type": "error", "message": f"An error occurred: {str(e)}"}
