"""Matched two-question Q1 pilot: production V1 vs an explicitly adapted HiREC.

Not a literature reproduction or publication benchmark. Only the previously
approved Q1 evidence can reach the API. Production memory/cache writes disabled.
"""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'finance-rag'))
from evaluation.research.hirec_api import HiRECAPIAdaptation, ModelCallBudget, BudgetExceeded
from scratch.run_research_pilot import NoAnswerCache, NoCompanyMemory

DOC = 'msft_fy26_q1_earnings'
QUESTIONS = [
    ('revenue', 'According to FY26_Q1_PressRelease.pdf, what was total revenue in FY26 Q1?', '$77.7 billion'),
    ('operating_income', 'According to FY26_Q1_PressRelease.pdf, what was operating income in FY26 Q1?', '$38.0 billion'),
]


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--limit', type=int, choices=(1, 2), default=2)
    parser.add_argument('--pair-spacing-seconds', type=float, default=60,
                        help='Space question pairs to reduce quota interference; excluded from request latency')
    parser.add_argument('--arm-spacing-seconds', type=float, default=60,
                        help='Space every system request to isolate account token-per-minute limits')
    args = parser.parse_args()
    if not 0 <= args.pair_spacing_seconds <= 60:
        parser.error('pair-spacing-seconds must be between 0 and 60')
    if not 0 <= args.arm_spacing_seconds <= 60:
        parser.error('arm-spacing-seconds must be between 0 and 60')
    from pypdf import PdfReader
    source = ROOT / 'data/raw/v1/microsoft/press/FY26_Q1_PressRelease.pdf'
    text = PdfReader(source).pages[0].extract_text()
    if not all(q[2] in text for q in QUESTIONS):
        raise ValueError('Source values changed; review pilot before execution')
    out = ROOT / 'eval_artifacts/raw/hirec_comparison' / datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out.mkdir(parents=True, exist_ok=False)
    manifest = {'kind': 'matched_live_pilot', 'not_publication_evidence': True,
                'faithful_paper_reproduction': False, 'baseline': HiRECAPIAdaptation.NAME,
                'source_pdf_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
                'review_status': 'AI_source_checked_not_human_verified',
                'questions': QUESTIONS[:args.limit], 'benchmark_sha256': digest(QUESTIONS[:args.limit]),
                'context_budget': {'max_formatted_evidence_chars': 16000, 'final_sources': 4},
                'call_budget': 8, 'max_completion_tokens': 400,
                'memory_regime': 'cold_no_memory_no_answer_cache', 'split': 'execution_pilot',
                'source_scope': [DOC], 'independent_answer_judgments': False,
                'pair_spacing_seconds': args.pair_spacing_seconds,
                'arm_spacing_seconds': args.arm_spacing_seconds,
                'code_hashes': {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                                for p in [ROOT/'evaluation/research/hirec_api.py',
                                          ROOT/'finance-rag/graph/neo4j_client.py',
                                          ROOT/'finance-rag/graph/graph_retriever.py',
                                          ROOT/'finance-rag/graph/source_fact_backfill.py',
                                          ROOT/'finance-rag/orchestration/workflow.py',
                                          ROOT/'finance-rag/orchestration/query_analyzer.py',
                                          ROOT/'finance-rag/orchestration/validator.py',
                                          ROOT/'finance-rag/orchestration/financial_facts.py']}}
    (out/'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    if not args.execute:
        print('Source preflight passed; no API calls.', out, flush=True)
        return
    from dotenv import load_dotenv
    load_dotenv(ROOT/'finance-rag/.env')
    if os.getenv('LLM_PROVIDER', 'groq') != 'groq':
        raise ValueError('API-only comparison required')
    from orchestration.query_orchestrator import QueryOrchestrator
    from orchestration.conversation_memory import ConversationMemory
    from orchestration.llm_gateway import LLMGateway
    from orchestration.financial_facts import quantities, same_quantity
    from evaluation.research.metrics import request_cost
    from langchain_groq import ChatGroq
    print('Loading services and approved Q1 evidence...', flush=True)
    try:
        services = QueryOrchestrator()
        corpus = services.db.get_all_chunks('workspace_default', 'microsoft', [DOC])
        if not corpus or any(c['document_id'] != DOC for c in corpus):
            raise ValueError('Q1 corpus scope failed')
    except Exception as exc:
        failure = {'stage': 'initialization', 'error_class': type(exc).__name__, 'not_a_scored_answer': True}
        (out/'initialization_error.json').write_text(json.dumps(failure), encoding='utf-8')
        print(failure, out, flush=True)
        return
    services.semantic_cache, services.company_memory = NoAnswerCache(), NoCompanyMemory()
    services.conversation_memory = ConversationMemory()
    manifest.update(provider=services.llm_gateway.provider, model=services.llm_gateway.model,
                    temperature=services.llm_gateway.temperature,
                    corpus_sha256=digest(sorted([{k: c.get(k) for k in ('chunk_id', 'document_id', 'content', 'evidence_ids')}
                                                 for c in corpus], key=lambda c: c['chunk_id'])))
    def configure(gateway):
        gateway.llm = ModelCallBudget(ChatGroq(model=gateway.model, temperature=gateway.temperature,
                                  max_tokens=400, max_retries=0, timeout=45), maximum=manifest['call_budget'])
        original = gateway.generate_evidence_grounded_answer
        def generate(**kwargs):
            context = kwargs['context']
            if len(context) > 16000:
                raise BudgetExceeded('Formatted evidence character cap exceeded')
            if set(re.findall(r'^Document: (.+)$', context, re.M)) != {DOC}:
                raise ValueError('Q1-only transfer scope failed')
            return original(**kwargs)
        gateway.generate_evidence_grounded_answer = generate
        return gateway
    baseline_gateway = LLMGateway(provider=manifest['provider'], model=manifest['model'], temperature=manifest['temperature'])
    configure(baseline_gateway)
    configure(services.llm_gateway)
    baseline = HiRECAPIAdaptation(services.retriever, services.embedder, baseline_gateway, corpus,
                                  final_k=4, iterations=3, max_context_chars=16000)
    manifest['baseline_document_index_seconds'] = baseline.index_seconds
    (out/'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    prices = json.loads((ROOT/'evaluation/research/prices_20261019.json').read_text())
    rows = []
    previous_pair_started = None
    previous_arm_started = None
    for index, (qid, question, expected) in enumerate(QUESTIONS[:args.limit]):
        if previous_pair_started is not None:
            remaining = args.pair_spacing_seconds - (time.perf_counter() - previous_pair_started)
            if remaining > 0:
                time.sleep(remaining)
        previous_pair_started = time.perf_counter()
        # Alternate execution order; this tiny sample still cannot establish latency superiority.
        order = ['v1', 'hirec_adaptation'] if index % 2 == 0 else ['hirec_adaptation', 'v1']
        for name in order:
            if previous_arm_started is not None:
                remaining = args.arm_spacing_seconds - (time.perf_counter() - previous_arm_started)
                if remaining > 0:
                    time.sleep(remaining)
            previous_arm_started = time.perf_counter()
            gateway = services.llm_gateway if name == 'v1' else baseline_gateway
            gateway.llm.counter['used'] = 0
            started = time.perf_counter()
            print('Running', qid, name, flush=True)
            if name == 'v1':
                result = services.process_query(question, 'workspace_default', 'microsoft',
                                                final_top_k=4, mmr_enabled=False, generation_mode='rag')
            else:
                result = baseline.answer(question, 'workspace_default', 'microsoft', document_ids=[DOC],
                                         query_type=services.analyzer.analyze(question)['query_type'])
            record = {'id': qid, 'system': name, 'question': question, 'reference_display_value': expected,
                      **result, 'latency_seconds': time.perf_counter()-started}
            record['comparison_arm'] = name
            record['model_call_budget_used'] = gateway.llm.counter['used']
            record['standard_list_price_estimate_usd'] = request_cost(record, prices)
            # Quantity presence is only a transparent diagnostic, not full correctness/support.
            reference = quantities(expected)[0]
            record['expected_quantity_present'] = any(same_quantity(q, reference) for q in quantities(record.get('answer', '')))
            (out/f'{qid}_{name}.json').write_text(json.dumps(record, indent=2), encoding='utf-8')
            row = {k: record.get(k) for k in ('id', 'system', 'error', 'abstained', 'expected_quantity_present',
                                             'latency_seconds', 'standard_list_price_estimate_usd')}
            row.update(input_tokens=record.get('usage', {}).get('input_tokens'),
                       output_tokens=record.get('usage', {}).get('output_tokens'),
                       model_calls=record.get('usage', {}).get('api_attempts'))
            rows.append(row)
            print(json.dumps(row), flush=True)
    summary = {'kind': 'matched_pilot_diagnostics_not_answer_accuracy', 'manifest': manifest, 'rows': rows,
               'paper_superiority_established': False}
    (out/'summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    print('Saved:', out, flush=True)


if __name__ == '__main__':
    main()
