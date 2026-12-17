"""User-approved live comparison; preserve diagnostics without modifying stored data."""
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from psycopg.conninfo import make_conninfo

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / '.env')
os.environ['SUPABASE_DB_URL'] = make_conninfo(
    os.environ['SUPABASE_DB_URL'], connect_timeout=15,
    options='-c default_transaction_read_only=on -c statement_timeout=20000')
sys.path.insert(0, str(ROOT / 'finance-rag'))
from orchestration.query_orchestrator import QueryOrchestrator
from langchain_groq import ChatGroq

question = 'comapre of "FY26_Q4_PressRelease.pdf and fy25 Q4'
started = time.perf_counter()
print('Initializing production workflow...', flush=True)
orchestrator = QueryOrchestrator()
orchestrator._update_memory = lambda *args, **kwargs: None
orchestrator.semantic_cache.lookup = lambda *args, **kwargs: {'hit': False}
orchestrator.semantic_cache.maybe_store = lambda *args, **kwargs: False
orchestrator.company_memory.admit = lambda *args, **kwargs: None
gateway = orchestrator.llm_gateway
assert gateway.provider == 'groq', 'This check was authorized for Groq only.'
gateway.llm = ChatGroq(model=gateway.model, temperature=0, max_tokens=gateway.max_tokens,
                       timeout=45, max_retries=0)
original_invoke = gateway.invoke_with_retry
gateway.invoke_with_retry = lambda prompt, max_tokens=None, **kwargs: original_invoke(
    prompt, max_tokens=max_tokens, retries=0)

validation_history = []
original_validate = orchestrator.validator.validate
def record_validation(*args, **kwargs):
    result = original_validate(*args, **kwargs)
    validation_history.append({'answer': args[1] if len(args) > 1 else kwargs.get('answer'),
                               'validation': result})
    return result
orchestrator.validator.validate = record_validation

print('Running the exact comparison against stored FY25 Q4 and FY26 Q4 evidence...', flush=True)
result = orchestrator.process_query(question, 'workspace_default', 'microsoft',
                                    conversation_id='verification_q4_comparison', generation_mode='rag',
                                    final_top_k=4, mmr_enabled=True, mmr_lambda=0.6)
stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
folder = ROOT / 'outputs' / 'live_q4_comparison' / stamp
folder.mkdir(parents=True, exist_ok=True)
report = {'question': question, 'model': gateway.model, 'elapsed_seconds': time.perf_counter()-started,
          'result': result, 'validation_history': validation_history,
          'database_writes_disabled': True,
          'website_retrieval_options': {'final_top_k': 4, 'mmr_enabled': True, 'mmr_lambda': 0.6}}
(folder / 'report.json').write_text(json.dumps(report, indent=2, default=str), encoding='utf-8')
(folder / 'answer.md').write_text(result.get('answer', ''), encoding='utf-8')
print(json.dumps({'report_path': str(folder / 'report.json'), 'abstained': result.get('abstained'),
                  'validation': result.get('validation'), 'answer': result.get('answer'),
                  'source_documents': sorted({s.get('document_id', '') for s in result.get('sources', [])}),
                  'usage': result.get('usage'), 'validation_attempts': len(validation_history)},
                 default=str, ensure_ascii=True), flush=True)
