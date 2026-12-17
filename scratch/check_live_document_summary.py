"""Run a real named-document summary and save its evidence/validation trace."""
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# This verification is local-only; never fall back to a cloud inference provider.
os.environ['LLM_PROVIDER'] = 'ollama'
os.environ['LLM_MODEL'] = 'qwen3:8b'
sys.path.insert(0, str(ROOT / 'finance-rag'))
from orchestration.query_orchestrator import QueryOrchestrator
from langchain_ollama import ChatOllama


if __name__ == '__main__':
    question = 'Summarize the key metrics in FY26_Q1_Slides.pdf'
    print('Initializing actual pipeline...', flush=True)
    orchestrator = QueryOrchestrator()
    assert orchestrator.llm_gateway.provider == 'ollama'
    orchestrator.llm_gateway.llm = ChatOllama(model='qwen3:8b', temperature=0,
                                             reasoning=False, num_predict=600, num_ctx=8192)
    print('Running live summary...', flush=True)
    started = time.perf_counter()
    events = list(orchestrator.process_query_stream(question, 'workspace_default', 'microsoft'))
    final = events[-1]
    trace = {'question': question, 'model': orchestrator.llm_gateway.model,
             'provider': orchestrator.llm_gateway.provider,
             'latency_seconds': time.perf_counter() - started, 'events': events}
    target = ROOT / 'eval_artifacts' / 'live_document_summary_check.json'
    target.write_text(json.dumps(trace, indent=2, default=str), encoding='utf-8')
    print(json.dumps(final, ensure_ascii=True, default=str), flush=True)
    print('Saved:', target, flush=True)
    if final.get('type') != 'done' or final.get('abstained') or final.get('validation_status') != 'PASS':
        raise SystemExit('Live summary did not pass; inspect saved trace.')
    if not final.get('sources') or any(s['document_id'] != 'msft_fy26_q1_investor' for s in final['sources']):
        raise SystemExit('Live summary source scope failed.')
