"""Shared V1 LangGraph workflow. Nodes coordinate existing domain services.

Execution state is fresh per request. A separate MessagesState graph with
InMemorySaver supplies thread-scoped short-term conversational memory.
"""
import copy
import logging
import re
import time
import uuid
from typing import Any, TypedDict

from langgraph.graph import StateGraph, START, END
from langgraph.config import get_stream_writer

from orchestration.document_scope import requested_filenames, resolve_document_scope, filter_document_scope
from orchestration.evidence_selection import select_evidence, ensure_comparison_coverage
from orchestration.validator import validate_temporal_alignment

logger = logging.getLogger(__name__)


class WorkflowState(TypedDict, total=False):
    query: str
    workspace_id: str
    company_id: str
    conversation_id: str
    options: dict[str, Any]
    streaming: bool
    resolution: Any
    effective_query: str
    history: str
    analysis: dict[str, Any]
    scope: Any
    rewritten_query: str
    candidates: list[dict]
    selected: list[dict]
    context: str
    sources: list[dict]
    calculation: Any
    answer: str
    validation: dict
    correction_attempts: int
    retry_attempts: int
    self_correction: Any
    targeted_retry: Any
    result: dict
    route: str
    steps: list[str]
    stage_seconds: dict[str, float]
    request_id: str
    usage_ledger: Any
    knowledge_diagnostics: dict[str, Any]
    retrieval_recovery_attempts: int
    recovery_changed: bool
    answer_origin: str
    statement_receipt: dict
    statement_answer: str


class FinanceWorkflow:
    def __init__(self, services):
        self.s = services
        graph = StateGraph(WorkflowState)
        for name in ('load_memory', 'analyze', 'cag', 'answer_cache', 'rewrite',
                     'hybrid_retrieve', 'knowledge_retrieve', 'select_context',
                     'prepare_context', 'calculate', 'generate', 'validate',
                     'recover_evidence', 'self_correct', 'targeted_retry', 'finalize', 'persist_memory'):
            graph.add_node(name, self._instrument(name, getattr(self, name)))
        graph.add_edge(START, 'load_memory')
        graph.add_edge('load_memory', 'analyze')
        graph.add_conditional_edges('analyze', lambda st: 'persist_memory' if st.get('result') else 'cag',
                                    ['persist_memory', 'cag'])
        graph.add_conditional_edges('cag', lambda st: 'persist_memory' if st.get('result') else 'answer_cache',
                                    ['persist_memory', 'answer_cache'])
        graph.add_conditional_edges('answer_cache', lambda st: 'persist_memory' if st.get('result') else 'rewrite',
                                    ['persist_memory', 'rewrite'])
        graph.add_edge('rewrite', 'hybrid_retrieve')
        graph.add_edge('hybrid_retrieve', 'knowledge_retrieve')
        graph.add_edge('knowledge_retrieve', 'select_context')
        graph.add_conditional_edges('select_context', lambda st: 'persist_memory' if st.get('result') else 'prepare_context',
                                    ['persist_memory', 'prepare_context'])
        graph.add_edge('prepare_context', 'calculate')
        graph.add_edge('calculate', 'generate')
        graph.add_edge('generate', 'validate')
        graph.add_conditional_edges('validate', self.validation_route,
                                    ['recover_evidence', 'self_correct', 'targeted_retry', 'finalize'])
        graph.add_conditional_edges('recover_evidence',
            lambda st: 'calculate' if st.get('recovery_changed') else 'validate', ['calculate','validate'])
        graph.add_edge('self_correct', 'validate')
        graph.add_edge('targeted_retry', 'validate')
        graph.add_edge('finalize', 'persist_memory')
        graph.add_edge('persist_memory', END)
        # ConversationThreadState is checkpointed separately; do not checkpoint
        # financial documents or request-local locks in this execution graph.
        memory = getattr(services, 'long_term_memory', None)
        self.graph = graph.compile(name='finance_v1', store=memory.get_store() if memory is not None else None)

    @staticmethod
    def emit(state, event):
        if state.get('streaming'):
            get_stream_writer()(event)

    def _instrument(self, name, function):
        def node(state):
            started = time.perf_counter()
            from orchestration.usage_tracking import usage_scope
            with usage_scope(state.get('usage_ledger'), name):
                update = function(state)
            times = dict(state.get('stage_seconds', {}))
            times[name] = times.get(name, 0.0) + time.perf_counter() - started
            update['steps'] = state.get('steps', []) + [name]
            update['stage_seconds'] = times
            return update
        return node

    def load_memory(self, st):
        self.emit(st, {'type': 'status', 'message': 'Loading conversation memory…'})
        conv = st.get('conversation_id') or f'conv_{uuid.uuid4().hex[:12]}'
        resolution = self.s.conversation_memory.resolve(
            conversation_id=conv, workspace_id=st['workspace_id'], company_id=st['company_id'], query=st['query'])
        effective = st['query'] if requested_filenames(st['query']) else resolution.resolved_query
        history = self.s.conversation_memory.format_history_for_prompt(
            conv, workspace_id=st['workspace_id'], company_id=st['company_id'])
        return {'conversation_id': conv, 'resolution': resolution, 'effective_query': effective,
                'history': history, 'correction_attempts': 0, 'retry_attempts': 0}

    def analyze(self, st):
        self.emit(st, {'type': 'status', 'message': 'Understanding your question…'})
        analysis = self.s.analyzer.analyze(st['effective_query'])
        if (getattr(st.get('resolution'), 'status', None) == 'AMBIGUOUS'
                and (getattr(st['resolution'], 'references', {}) or {}).get('missing') == 'fiscal_year'):
            result = self.s._build_insufficient_evidence_response(st['query'])
            result['answer'] = 'Which fiscal year should this quarter refer to? Please specify, for example, FY26 Q4.'
            result['analysis'] = analysis
            return {'analysis': analysis, 'result': result, 'route': 'needs_clarification'}
        from orchestration.direct_fact_answer import company_matches
        # Name-like active company IDs can be checked deterministically. Opaque
        # IDs require the usual resolver; do not guess their display names.
        if (re.fullmatch(r'[A-Za-z][A-Za-z_ -]{1,80}',str(st['company_id']))
                and not company_matches(st['effective_query'],st['company_id'])):
            response=self.s._build_insufficient_evidence_response(st['query'])
            response['analysis']=analysis
            response['abstention']['reason']='COMPANY_SCOPE_MISMATCH'
            response['answer']='Insufficient evidence for the explicitly requested company in the active company scope.'
            return {'analysis':analysis,'result':response,'route':'company_scope_mismatch'}
        if re.search(r'\b(?:all four|each|every)\s+(?:fiscal\s+)?quarters?\b', st['effective_query'], re.I):
            from orchestration.fiscal_periods import extract_fiscal_periods
            requested = extract_fiscal_periods(st['effective_query'])
            years = {p for p in requested if 'Q' not in p}
            if len(years) == 1 and not any('Q' in p for p in requested):
                year = next(iter(years))
                analysis['fiscal_periods'] = [f'{year}Q{q}' for q in range(1,5)]
                analysis['requires_multi_document'] = True
        scope = resolve_document_scope(self.s.db, st['workspace_id'], st['company_id'], st['effective_query'])
        update = {'analysis': analysis, 'scope': scope}
        if scope:
            analysis['document_ids'] = scope['document_ids']
            if scope['missing']:
                update['result'] = self.s._build_missing_document_response(st['query'], scope['missing'])
                update['route'] = 'missing_document'
        return update

    def cag(self, st):
        self.emit(st, {'type': 'status', 'message': 'Checking generation route…'})
        analysis = dict(st['analysis'])
        result = self.s._try_cag(st['options'].get('generation_mode'), st['effective_query'],
                                 st['workspace_id'], st['company_id'], analysis, st['history'])
        update = {'analysis': analysis}
        if result is not None:
            update.update(result=result, route='cag')
        return update

    def answer_cache(self, st):
        self.emit(st, {'type': 'status', 'message': 'Checking previous answers…'})
        cached = self.s.semantic_cache.lookup(workspace_id=st['workspace_id'], company_id=st['company_id'],
                                               query=st['effective_query'], analysis=st['analysis'])
        if not cached.get('hit'):
            return {}
        result = copy.deepcopy(cached['response'])
        ids = st['analysis'].get('document_ids')
        if ids is not None and (not result.get('sources') or any(s.get('document_id') not in ids for s in result['sources'])):
            return {}
        return {'result': result, 'route': 'answer_cache'}

    def rewrite(self, st):
        return {'rewritten_query': self.s.rewriter.rewrite(st['effective_query'])}

    def hybrid_retrieve(self, st):
        self.emit(st, {'type': 'status', 'message': 'Searching your documents…'})
        if st['analysis'].get('query_type') == 'CONVERSATIONAL':
            return {'candidates': []}
        opts = st['options']
        result = self.s.retriever.retrieve(
            query=st['rewritten_query'], workspace_id=st['workspace_id'], company_id=st['company_id'],
            dense_top_k=opts['dense_top_k'], bm25_top_k=opts['bm25_top_k'], rrf_top_k=opts['rrf_top_k'],
            document_ids=st['analysis'].get('document_ids'), target_periods=st['analysis'].get('fiscal_periods') or None)
        return {'candidates': result['results']}

    def knowledge_retrieve(self, st):
        if st['analysis'].get('query_type') == 'CONVERSATIONAL':
            return {}
        self.emit(st, {'type': 'status', 'message': 'Checking graph and company knowledge…'})
        candidates = list(st['candidates'])
        seen = {c['chunk_id'] for c in candidates}
        diagnostics = {}
        memory = getattr(self.s, 'long_term_memory', None)
        if memory is not None:
            observation = {'document_ids': [], 'rehydrated_chunks': 0, 'new_candidates': 0}
            diagnostics['document_memory'] = observation
            try:
                documents = memory.find_documents(self.s.db, st['workspace_id'], st['company_id'], st['effective_query'])
                document_ids = [d['document_id'] for d in documents]
                observation['document_ids'] = document_ids
                if document_ids:
                    chunks = filter_document_scope(self.s.db.get_all_chunks(
                        st['workspace_id'], st['company_id'], document_ids), st['analysis'])
                    observation['rehydrated_chunks'] = len(chunks)
                    selected = select_evidence(chunks, st['effective_query'], st['analysis'], 15)
                    for chunk in selected:
                        if chunk['chunk_id'] not in seen:
                            candidates.append({**chunk, 'retrieval_source': 'document_memory'})
                            seen.add(chunk['chunk_id'])
                            observation['new_candidates'] += 1
            except Exception as exc:
                observation['error_class'] = type(exc).__name__
                logger.warning('Long-term document lookup unavailable; retaining hybrid evidence', exc_info=True)
        for origin in ('company_memory', 'graph'):
            observation = {'evidence_ids': [], 'rehydrated_chunks': 0, 'new_candidates': 0}
            diagnostics[origin] = observation
            try:
                if origin == 'company_memory':
                    memory = self.s.company_memory.get_relevant_memory(st['workspace_id'], st['company_id'], st['effective_query'])
                    if isinstance(memory.get('reuse_diagnostics'), dict):
                        observation['reuse_verification'] = memory['reuse_diagnostics']
                    ids = {eid for r in memory.get('records', []) for eid in r.get('source_evidence_ids', [])} if memory.get('hit') else set()
                else:
                    facts = self.s.graph_retriever.retrieve(workspace_id=st['workspace_id'], company_id=st['company_id'],
                              query=st['effective_query'], analysis=st['analysis'], top_k=20)
                    ids = {f['evidence_id'] for f in facts}
                observation['evidence_ids'] = sorted(ids)
                if ids:
                    chunks = self.s.db.get_chunks_by_evidence_ids(st['workspace_id'], st['company_id'], sorted(ids))
                    observation['rehydrated_chunks'] = len(chunks)
                    for chunk in chunks:
                        if chunk['chunk_id'] not in seen:
                            candidates.append({**chunk, 'retrieval_source': origin})
                            seen.add(chunk['chunk_id'])
                            observation['new_candidates'] += 1
            except Exception as exc:
                observation['error_class'] = type(exc).__name__
                logger.warning('%s retrieval unavailable; retaining hybrid evidence', origin, exc_info=True)
        return {'candidates': filter_document_scope(candidates, st['analysis']),
                'knowledge_diagnostics': diagnostics}

    def select_context(self, st):
        opts, analysis = st['options'], st['analysis']
        pool = filter_document_scope(st['candidates'], analysis)
        if st.get('scope') and (analysis.get('is_summary') or analysis.get('requires_multi_document')):
            pool = self.s.db.get_all_chunks(st['workspace_id'], st['company_id'], analysis['document_ids'])
        top_k = opts['rrf_top_k'] if opts['mmr_enabled'] else opts['final_top_k']
        if self.s.use_cross_encoder and self.s.reranker:
            selected = self.s.reranker.rerank(query=st['rewritten_query'], candidates=pool, top_k=top_k)
        else:
            selected = select_evidence(pool, st['effective_query'], analysis, top_k)
        if opts['mmr_enabled'] and selected:
            embeddings = self.s.db.get_embeddings_for_chunks([c['chunk_id'] for c in selected])
            selected = self.s.mmr_selector.select(candidates=selected, embeddings=embeddings,
                         k=opts['final_top_k'], lambda_value=opts['mmr_lambda'])
        if analysis.get('is_summary'):
            selected = select_evidence(pool, st['effective_query'], analysis, max(opts['final_top_k'], 8))
        selected = ensure_comparison_coverage(self.s.db, st['workspace_id'], st['company_id'],
                                              selected, st['effective_query'], analysis)
        selected = filter_document_scope(selected, analysis)
        periods = analysis.get('fiscal_periods') or []
        update = {'selected': selected}
        if not selected and analysis.get('query_type') != 'CONVERSATIONAL':
            update.update(result=self.s._build_insufficient_evidence_response(st['query']), route='empty')
        elif len(periods) == 1 and selected and validate_temporal_alignment(periods[0], selected) != 'PASS':
            update.update(result=self.s._build_temporal_mismatch_response(st['query'], periods[0]), route='temporal_mismatch')
        return update

    def prepare_context(self, st):
        opts = st['options']
        chunks = self.s.context_expander.expand(st['selected'], mode=opts['context_expansion_mode'],
                      superchunk_window=opts['superchunk_window']) if st['selected'] else []
        chunks = filter_document_scope(chunks, st['analysis'])
        chunks = self.s.context_builder.unique_chunks(chunks)
        sources = [{**c, 'page': c.get('page_start'), 'metadata': c.get('metadata') or {},
                    'evidence_ids': c.get('evidence_ids', []), 'rank': i}
                   for i, c in enumerate(chunks, 1)]
        return {'context': self.s.context_builder.build_context(chunks), 'sources': sources}

    def calculate(self, st):
        self.emit(st, {'type': 'status', 'message': 'Preparing evidence and calculations…'})
        from orchestration.direct_fact_answer import company_matches
        if (company_matches(st['effective_query'],st.get('company_id'))
                and ((st['analysis'].get('requires_multi_document') and not st['analysis'].get('target_metrics'))
                     or re.search(r'full.year|annual.*revenue|operating margin|compare.*net income|revenue.*growth|growth.*revenue', st['effective_query'], re.I)
                     or (st['analysis'].get('direct_fact_lookup') and re.search(r'net income|total revenue',st['effective_query'],re.I)))):
            from verification.statement_reader import read_statement
            try:
                pool=self.s.db.get_all_chunks(st['workspace_id'],st['company_id'])
                tool=read_statement(filter_document_scope(pool,st['analysis']),st['effective_query'],st['analysis']) if isinstance(pool,list) else None
            except Exception:
                logger.warning('Statement tool unavailable; retaining normal grounded path',exc_info=True)
                tool=None
            if tool:
                return {'calculation':None,'statement_receipt':tool['receipt'],
                        'statement_answer':tool['answer'],'sources':tool['sources']}
        calculation = None
        if st['analysis'].get('query_type') == 'NUMERICAL' and not st['analysis'].get('direct_fact_lookup'):
            plan = self.s.llm_gateway.extract_calculation_plan(st['context'], st['rewritten_query'])
            if plan and plan.get('operation') != 'none':
                from verification.financial_calculation import calculate_with_sources
                calculation = calculate_with_sources(self.s.calculator, plan, st['sources'], st['effective_query'])
        return {'calculation': calculation}

    def generate(self, st):
        self.emit(st, {'type': 'metadata', 'conversation_id': st['conversation_id'],
                       'sources': st['sources'], 'calculation': st.get('calculation'), 'cached': False})
        self.emit(st, {'type': 'status', 'message': 'Writing your answer…'})
        if st.get('statement_receipt'):
            self.emit(st, {'type':'token','token':st['statement_answer']})
            return {'answer':st['statement_answer'],'answer_origin':'verified_statement_tool'}
        from orchestration.direct_fact_answer import direct_fact_answer
        extracted = direct_fact_answer(st['effective_query'], st['analysis'], st['sources'], st['company_id'])
        if extracted is not None:
            self.emit(st, {'type': 'token', 'token': extracted})
            return {'answer': extracted, 'answer_origin': 'verified_source_fact'}
        generation_type = st['analysis'].get('query_type', 'FACTUAL')
        if generation_type == 'NUMERICAL' and st['analysis'].get('requires_multi_document'):
            generation_type = 'COMPARISON'
        kwargs = dict(context=st['context'], question=st['rewritten_query'],
                      calculation_result=st.get('calculation'), conversation_history=st['history'],
                      query_type=generation_type)
        if st['streaming']:
            parts = []
            for token in self.s.llm_gateway.stream_evidence_grounded_answer(**kwargs):
                parts.append(token)
                self.emit(st, {'type': 'token', 'token': token})
            answer = ''.join(parts)
        else:
            answer = self.s.llm_gateway.generate_evidence_grounded_answer(**kwargs)
        return {'answer': answer, 'answer_origin': 'model_generation'}

    def validate(self, st):
        self.emit(st, {'type': 'status', 'message': 'Checking figures and sources…'})
        if st.get('statement_receipt'):
            from verification.statement_reader import verify_statement
            return {'validation':verify_statement(st['answer'],st['statement_receipt'],st['sources'],
                                                  st['effective_query'],st['analysis'])}
        if st['analysis'].get('query_type') in ('CONCEPTUAL','CONVERSATIONAL','EXPLANATORY'):
            from orchestration.financial_facts import quantities
            if not quantities(st['answer']):
                return {'validation': {'status': 'PASS', 'issues': []}}
        return {'validation': self.s.validator.validate(
            question=st['effective_query'], answer=st['answer'], context_str=st['context'], sources=st['sources'],
            calculation_result=st.get('calculation'), analysis=st['analysis'])}

    def validation_route(self, st):
        validation = st['validation']
        if st.get('statement_receipt'):
            # Raw tool evidence is not a generation prompt. A failed tool
            # re-verification must abstain, not send unbudgeted tables to an LLM.
            return 'finalize'
        if (st.get('retrieval_recovery_attempts',0) < 1
                and st['analysis'].get('requires_multi_document')
                and self.s.abstention_policy._is_llm_abstention(st['answer'])):
            return 'recover_evidence'
        if validation.get('status') == 'FAIL':
            if (st.get('retrieval_recovery_attempts',0) < 1
                    and any(i.get('level') in ('evidence','temporal') for i in validation.get('issues',[]))):
                return 'recover_evidence'
            if st.get('correction_attempts', 0) < 1 and self.s.self_corrector.should_correct(validation):
                return 'self_correct'
            if st.get('retry_attempts', 0) < 1 and self.s.targeted_retry.should_retry(validation):
                return 'targeted_retry'
        return 'finalize'

    def recover_evidence(self, st):
        """One bounded internal retrieval round; never use benchmark answers."""
        from orchestration.financial_facts import metrics
        self.emit(st, {'type':'status','message':'Retrieving additional evidence for missing financial support…'})
        periods = st['analysis'].get('fiscal_periods') or ['']
        measures = metrics(st['effective_query'])
        if 'operating margin' in measures:
            measures = ['operating income','revenue']
        focused = st['effective_query'] + ' ' + ' '.join(measures)
        pool=list(st['candidates']); seen={c['chunk_id'] for c in pool}; errors=[]
        for period in periods[:4]:
            try:
                result=self.s.retriever.retrieve(query=f'{focused} {period}'.strip(),
                    workspace_id=st['workspace_id'],company_id=st['company_id'],
                    dense_top_k=15,bm25_top_k=15,rrf_top_k=15,
                    target_periods=[period] if period else None,
                    document_ids=st['analysis'].get('document_ids'))
                for chunk in result.get('results',[]):
                    if chunk['chunk_id'] not in seen:
                        pool.append(chunk);seen.add(chunk['chunk_id'])
            except Exception as exc:
                errors.append(type(exc).__name__)
        temp={**st,'candidates':pool}
        selected=self.select_context(temp)
        if selected.get('result'):
            return {'retrieval_recovery_attempts':1,'recovery_changed':False}
        temp.update(selected)
        prepared=self.prepare_context(temp)
        changed=prepared['context']!=st['context']
        diagnostics=copy.deepcopy(st.get('knowledge_diagnostics',{}))
        diagnostics['evidence_recovery']={'queries':min(len(periods),4),'new_candidates':len(pool)-len(st['candidates']),
                                          'context_changed':changed,'errors':errors}
        return {'candidates':pool,**selected,**prepared,'retrieval_recovery_attempts':1,
                'recovery_changed':changed,'knowledge_diagnostics':diagnostics}

    def self_correct(self, st):
        self.emit(st, {'type': 'status', 'message': 'Revising the answer using validation feedback…'})
        correction = self.s.self_corrector.correct(question=st['effective_query'], original_answer=st['answer'],
                         context_str=st['context'], validation_result=st['validation'], calculation_result=st.get('calculation'))
        answer = correction.get('corrected_answer') if correction.get('corrected') else None
        return {'self_correction': correction, 'correction_attempts': st.get('correction_attempts', 0) + 1,
                'answer': answer or st['answer']}

    def targeted_retry(self, st):
        self.emit(st, {'type': 'status', 'message': 'Retrying with the specific validation issues…'})
        retry = self.s.targeted_retry.retry(question=st['effective_query'], current_answer=st['answer'],
                   context_str=st['context'], validation_result=st['validation'], calculation_result=st.get('calculation'))
        answer = retry.get('retry_answer') if retry.get('retried') else None
        return {'targeted_retry': retry, 'retry_attempts': st.get('retry_attempts', 0) + 1,
                'answer': answer or st['answer']}

    def finalize(self, st):
        abstention = self.s.abstention_policy.evaluate(retrieved_chunks_count=len(st['sources']),
                     final_validation=st['validation'], calculation=st.get('calculation'), original_answer=st['answer'])
        result = {'query': st['query'], 'analysis': st['analysis'], 'sources': st['sources'],
                  'answer_origin': st.get('answer_origin', 'model_generation'),
                  'retrieved_chunks': len(st['sources']), 'validation': st['validation'],
                  'answer': abstention['message'] if abstention['abstained'] else st['answer'],
                  'abstained': abstention['abstained'], 'abstention': abstention, 'cache': {'hit': False}}
        for key in ('calculation', 'self_correction', 'targeted_retry', 'statement_receipt'):
            if st.get(key):
                result[key] = st[key]
        return {'result': result, 'route': 'rag'}

    def persist_memory(self, st):
        result = copy.deepcopy(st['result'])
        result['conversation_id'] = st['conversation_id']
        if st.get('usage_ledger') is not None:
            result['usage'] = st['usage_ledger'].summary()
        result['workflow'] = {'engine': 'langgraph', 'version': 'v1-source-bound-3', 'request_id': st['request_id'],
                              'route': st.get('route'), 'nodes': st.get('steps', []) + ['persist_memory'],
                              'stage_seconds': st.get('stage_seconds', {})}
        if self.graph.store is not None:
            result['workflow']['long_term_memory'] = {'engine': 'langgraph_postgres_store', 'scope': 'workspace_company'}
        if getattr(self.s.conversation_memory, 'memory_backend', None) == 'langgraph_in_memory':
            result['workflow']['short_term_memory'] = {'engine': 'langgraph_in_memory', 'storage': 'ram', 'scope': 'conversation'}
        if getattr(self.s, 'capture_retrieval_traces', False) is True:
            result['retrieved_candidates'] = copy.deepcopy(st.get('candidates', []))
            result['context_candidates'] = copy.deepcopy(st.get('selected', []))
        if st.get('knowledge_diagnostics'):
            diagnostics = copy.deepcopy(st['knowledge_diagnostics'])
            graph_ids = set(diagnostics.get('graph', {}).get('evidence_ids', []))
            diagnostics['selected_sources_with_graph_evidence'] = sum(
                bool(graph_ids.intersection(source.get('evidence_ids') or []))
                for source in result.get('sources', []))
            result['workflow']['knowledge_diagnostics'] = diagnostics
        if st['analysis'].get('cag_fallback'):
            result['cag'] = {'mode': 'rag', 'fallback_reason': st['analysis']['cag_fallback']}
        if st.get('route') == 'rag':
            self.s.semantic_cache.maybe_store(workspace_id=st['workspace_id'], company_id=st['company_id'],
                                              query=st['effective_query'], result=result)
            if result['validation'].get('status') == 'PASS' and not result.get('abstained'):
                try:
                    self.s.company_memory.admit(st['workspace_id'], st['company_id'], st['effective_query'], result)
                except Exception:
                    logger.warning('Company memory write failed', exc_info=True)
        # Missing document and retrieval-empty responses did not previously add a turn.
        if st.get('route') not in ('missing_document', 'empty', 'temporal_mismatch'):
            self.s._update_memory(st['conversation_id'], st['workspace_id'], st['company_id'],
                                  st['query'], st['effective_query'], st['resolution'], result)
        if st.get('route') != 'rag':
            self.emit(st, {'type': 'metadata', 'conversation_id': st['conversation_id'], 'sources': result.get('sources', []),
                           'calculation': result.get('calculation'), 'cached': st.get('route') == 'answer_cache',
                           'cag': result.get('cag')})
            self.emit(st, {'type': 'token', 'token': result['answer']})
        self.emit(st, {'type': 'done', 'answer': result['answer'], 'sources': result.get('sources', []),
                       'conversation_id': st['conversation_id'], 'calculation': result.get('calculation'),
                       'validation_status': result.get('validation', {}).get('status', 'NOT_APPLICABLE'),
                       'abstained': result.get('abstained', False), 'abstention': result.get('abstention'),
                       'cag': result.get('cag'), 'workflow': result['workflow'], 'usage': result.get('usage')})
        return {'result': result}
