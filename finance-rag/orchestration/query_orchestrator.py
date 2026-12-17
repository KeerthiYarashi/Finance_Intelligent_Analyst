import os
import re
from typing import Dict, Any
import logging
import threading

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
from orchestration.validator import EvidenceValidator
from orchestration.self_correction import SelfCorrector
from orchestration.targeted_retry import TargetedRetry
from orchestration.abstention import AbstentionPolicy
from orchestration.semantic_cache import SemanticCache
from orchestration.conversation_memory import ConversationTurn
from orchestration.langgraph_memory import LangGraphConversationMemory
from orchestration.company_memory import CompanyMemory
from orchestration.long_term_store import get_long_term_store
from graph.neo4j_client import Neo4jClient
from graph.graph_retriever import GraphRetriever
from orchestration.mmr import MMRSelector

logger = logging.getLogger(__name__)
_workflow_creation_lock = threading.Lock()

class QueryOrchestrator:
    """
    Domain-service container and compatibility facade for V1's LangGraph.
    Both response modes execute orchestration.workflow.FinanceWorkflow.
    """
    
    def __init__(self):
        self.analyzer = QueryAnalyzer()
        self.rewriter = QueryRewriter()
        self.context_builder = ContextBuilder()
        self.llm_gateway = LLMGateway()
        
        # Retrieval dependencies
        self.db = PostgresStorage()
        self.long_term_memory = get_long_term_store(self.db)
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
        self.conversation_memory = LangGraphConversationMemory()
        self.company_memory = CompanyMemory(self.db, long_term_memory=self.long_term_memory)
        from orchestration.cag_api import GroqCAGEngine
        self._cag_engine = GroqCAGEngine(self.db)
        
        # Phase 20: Graph Retrieval
        self.neo4j = Neo4jClient()
        self.graph_retriever = GraphRetriever(self.neo4j)
        
        # Phase 21: MMR
        self.mmr_selector = MMRSelector()

    def _get_workflow(self):
        with _workflow_creation_lock:
            if not hasattr(self, '_finance_workflow'):
                from orchestration.workflow import FinanceWorkflow
                self._finance_workflow = FinanceWorkflow(self)
        return self._finance_workflow

    @staticmethod
    def _workflow_input(values, streaming):
        import uuid
        from orchestration.usage_tracking import UsageLedger
        option_names = ('dense_top_k', 'bm25_top_k', 'rrf_top_k', 'final_top_k',
                        'context_expansion_mode', 'superchunk_window', 'mmr_enabled',
                        'mmr_lambda', 'generation_mode')
        return {'query': values['query'], 'workspace_id': values['workspace_id'],
                'company_id': values['company_id'], 'conversation_id': values['conversation_id'],
                'options': {name: values[name] for name in option_names}, 'streaming': streaming,
                'steps': [], 'stage_seconds': {}, 'request_id': uuid.uuid4().hex,
                'usage_ledger': UsageLedger()}
        
    def process_query(self, query: str, workspace_id: str, company_id: str, conversation_id: str = "", dense_top_k: int = 15, bm25_top_k: int = 15, rrf_top_k: int = 15, final_top_k: int = 4, context_expansion_mode: str = "none", superchunk_window: int = 1, mmr_enabled: bool = False, mmr_lambda: float = 0.5, generation_mode: str = None) -> Dict[str, Any]:
        """Run the shared LangGraph workflow and return its final response."""
        if not query or not query.strip():
            return self._build_error_response("Query cannot be empty.")
        values = locals().copy()
        try:
            state = self._workflow_input(values, streaming=False)
            result = self._get_workflow().graph.invoke(state, config={"recursion_limit": 40})['result']
            result['usage'] = state['usage_ledger'].summary()
            return result
        except Exception as exc:
            logger.error('LangGraph orchestration failed', exc_info=True)
            result = self._build_error_response(f'An internal error occurred: {exc}')
            if 'state' in locals():
                result['usage'] = state['usage_ledger'].summary()
            return result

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

    def process_query_stream(self, query: str, workspace_id: str, company_id: str, conversation_id: str = "", dense_top_k: int = 15, bm25_top_k: int = 15, rrf_top_k: int = 15, final_top_k: int = 4, context_expansion_mode: str = "none", superchunk_window: int = 1, mmr_enabled: bool = False, mmr_lambda: float = 0.5, generation_mode: str = None):
        """Expose token/status events from the same LangGraph as process_query."""
        if not query or not query.strip():
            yield {'type': 'error', 'message': 'Query cannot be empty.'}
            return
        values = locals().copy()
        try:
            state = self._workflow_input(values, streaming=True)
            for event in self._get_workflow().graph.stream(state, config={"recursion_limit": 40}, stream_mode='custom', version='v2'):
                if event['type'] == 'custom':
                    yield event['data']
        except Exception as exc:
            logger.error('Streaming LangGraph orchestration failed', exc_info=True)
            event = {'type': 'error', 'message': f'An error occurred: {exc}'}
            if 'state' in locals():
                event['usage'] = state['usage_ledger'].summary()
            yield event
