"""Two-question Q1 execution/usage pilot, not a publication benchmark.

Uses the existing API gateway and approved Q1 press-release scope. Persistent
memory/cache writes are disabled. Questions are checked against page 1 locally;
source checking is AI-assisted, not independent human verification.
"""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'finance-rag'))


class NoAnswerCache:
    def lookup(self, **kwargs):
        return {'hit': False}
    def maybe_store(self, **kwargs):
        return False


class NoCompanyMemory:
    def get_relevant_memory(self, *args):
        return {'hit': False, 'records': []}
    def admit(self, *args):
        return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute', action='store_true', help='Run actual API calls, not just source preflight')
    parser.add_argument('--limit', type=int, default=2, choices=(1, 2))
    parser.add_argument('--force-calculation-plan', action='store_true',
                        help='Matched ablation: retain the former unnecessary planning call')
    args = parser.parse_args()
    from pypdf import PdfReader
    source = ROOT / 'data/raw/v1/microsoft/press/FY26_Q1_PressRelease.pdf'
    text = PdfReader(source).pages[0].extract_text()
    for expected in ('Revenue was $77.7 billion', 'Operating income was $38.0 billion'):
        if expected not in text:
            raise ValueError('Pilot source changed; re-review its ground truth before execution')
    questions = [
        ('pilot_revenue', 'According to FY26_Q1_PressRelease.pdf, what was total revenue in FY26 Q1?', '$77.7 billion'),
        ('pilot_operating_income', 'According to FY26_Q1_PressRelease.pdf, what was operating income in FY26 Q1?', '$38.0 billion'),
    ][:args.limit]
    out = ROOT / 'eval_artifacts/raw/research_pilot' / datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out.mkdir(parents=True, exist_ok=False)
    manifest = {'kind': 'live_execution_usage_pilot', 'not_publication_evidence': True,
                'review_status': 'AI_source_checked_not_human_verified',
                'document_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
                'source_file': str(source.relative_to(ROOT)), 'source_page': 1,
                'persistent_memory_writes': False, 'answer_cache': False, 'questions': questions}
    manifest['force_calculation_plan'] = args.force_calculation_plan
    manifest['code_hashes'] = {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
                             for name in ('finance-rag/orchestration/workflow.py',
                                          'finance-rag/orchestration/query_analyzer.py',
                                          'finance-rag/orchestration/usage_tracking.py')}
    (out / 'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    if not args.execute:
        print('Source preflight passed. No API calls made.', out, flush=True)
        return
    from dotenv import load_dotenv
    load_dotenv(ROOT / 'finance-rag/.env')
    if os.getenv('LLM_PROVIDER', 'groq') != 'groq':
        raise ValueError('Pilot requires an API provider; local inference is not authorized for this experiment')
    from orchestration.query_orchestrator import QueryOrchestrator
    from orchestration.conversation_memory import ConversationMemory
    from evaluation.research.metrics import request_cost
    print('Initializing production V1 services for read-only scoped pilot...', flush=True)
    try:
        orchestrator = QueryOrchestrator()
    except Exception as exc:
        failure = {'stage': 'service_initialization', 'error_class': type(exc).__name__,
                   'not_a_scored_answer': True, 'api_calls_started_by_pilot': False}
        (out / 'initialization_error.json').write_text(json.dumps(failure, indent=2), encoding='utf-8')
        print(json.dumps(failure), out, flush=True)
        return
    orchestrator.semantic_cache = NoAnswerCache()
    orchestrator.company_memory = NoCompanyMemory()
    orchestrator.conversation_memory = ConversationMemory()
    if args.force_calculation_plan:
        original_analyze = orchestrator.analyzer.analyze
        def analyze(question):
            return {**original_analyze(question), 'direct_fact_lookup': False}
        orchestrator.analyzer.analyze = analyze
    original_generate = orchestrator.llm_gateway.generate_evidence_grounded_answer
    original_plan = orchestrator.llm_gateway.extract_calculation_plan
    def guard(context):
        import re
        docs = set(re.findall(r'^Document: (.+)$', context, re.M))
        if not docs or docs != {'msft_fy26_q1_earnings'}:
            raise ValueError('Q1-only pilot evidence scope failed before API transfer')
    def generate(**kwargs):
        guard(kwargs['context'])
        return original_generate(**kwargs)
    def plan(context, question):
        guard(context)
        return original_plan(context, question)
    orchestrator.llm_gateway.generate_evidence_grounded_answer = generate
    orchestrator.llm_gateway.extract_calculation_plan = plan
    prices = json.loads((ROOT / 'evaluation/research/prices_20261019.json').read_text())
    for qid, question, expected in questions:
        print('Running', qid, flush=True)
        started = time.perf_counter()
        values = dict(query=question, workspace_id='workspace_default', company_id='microsoft',
                      conversation_id='', dense_top_k=15, bm25_top_k=15, rrf_top_k=15, final_top_k=4,
                      context_expansion_mode='none', superchunk_window=1, mmr_enabled=False,
                      mmr_lambda=.5, generation_mode='rag')
        state = orchestrator._workflow_input(values, False)
        try:
            final_state = orchestrator._get_workflow().graph.invoke(state, config={'recursion_limit': 40})
            result = final_state['result']
            candidates = final_state.get('candidates')
        except Exception as exc:
            # Keep failure class and measured usage, not raw request/secret-bearing exceptions.
            result = {'error': True, 'error_class': type(exc).__name__, 'abstained': False,
                      'usage': state['usage_ledger'].summary()}
            candidates = None
        record = {'id': qid, 'question': question, 'reference_display_value': expected,
                  'reference_review_status': 'AI_source_checked_not_human_verified',
                  **result, 'latency_seconds': time.perf_counter() - started,
                  'retrieved_candidates': [{'chunk_id': c.get('chunk_id'), 'document_id': c.get('document_id'),
                                             'evidence_ids': c.get('evidence_ids')} for c in candidates] if candidates is not None else None}
        record['standard_list_price_estimate_usd'] = request_cost(record, prices)
        path = out / f'{qid}.json'
        path.write_text(json.dumps(record, indent=2), encoding='utf-8')
        print(json.dumps({'id': qid, 'error': record.get('error'), 'answer': record.get('answer'),
                          'abstained': record.get('abstained'), 'usage': record.get('usage'),
                          'standard_list_price_estimate_usd': record['standard_list_price_estimate_usd']}), flush=True)
    print('Saved pilot traces:', out, flush=True)


if __name__ == '__main__':
    main()
