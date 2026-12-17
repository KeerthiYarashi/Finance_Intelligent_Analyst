"""Verify the reported growth question against stored PDFs without model calls."""
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'finance-rag'))
from dotenv import load_dotenv
load_dotenv(ROOT / '.env')
from storage.postgres import PostgresStorage
from orchestration.workflow import FinanceWorkflow
from orchestration.query_analyzer import QueryAnalyzer
from orchestration.abstention import AbstentionPolicy

query = 'Calculate Microsoft’s revenue growth from FY25 Q4 to FY26 Q4. Show the source values and formula.'
gateway = Mock()
gateway.extract_calculation_plan.side_effect = AssertionError('Unexpected LLM call')
gateway.generate_evidence_grounded_answer.side_effect = AssertionError('Unexpected LLM call')
services = SimpleNamespace(db=PostgresStorage(), llm_gateway=gateway, long_term_memory=None,
                           abstention_policy=AbstentionPolicy())
workflow = FinanceWorkflow(services)
state = dict(effective_query=query, rewritten_query=query, query=query,
    analysis=QueryAnalyzer().analyze(query), company_id='microsoft', workspace_id='workspace_default',
    streaming=False, sources=[], context='', history='', conversation_id='growth_verification')
state.update(workflow.calculate(state))
assert state.get('statement_receipt'), 'Statement tool did not bind the requested operands'
state.update(workflow.generate(state))
state.update(workflow.validate(state))
state.update(workflow.finalize(state))
result = state['result']
assert result['validation']['status'] == 'PASS' and not result['abstained'], result['validation']
assert {s['document_id'] for s in result['sources']} >= {'msft_fy25_q4_earnings', 'msft_fy26_q4_earnings'}
assert gateway.mock_calls == [], gateway.mock_calls
report = {'question': query, 'answer': result['answer'], 'validation': result['validation'],
          'abstained': result['abstained'], 'source_documents': sorted({s['document_id'] for s in result['sources']}),
          'receipt': result['statement_receipt'], 'llm_calls': 0}
target = ROOT / 'outputs' / 'revenue_growth_statement_verification.json'
target.write_text(json.dumps(report, indent=2, default=str), encoding='utf-8')
print(json.dumps(report, default=str, ensure_ascii=True))
