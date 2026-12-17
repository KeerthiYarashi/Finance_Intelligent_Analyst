"""Verify HiREC's reported arithmetic failure against the issuer's source.

Re-executes the paper-reported rounded operand program, not the authors' full
retriever/LLM. Tests a standalone experimental source-binding adapter.
"""
import datetime
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'finance-rag'))
from verification.operand_binding import bind_free_cash_flow,verify_proposal

source=ROOT/'eval_artifacts/raw/published_failure_verification/input/general_mills_2020_release.html'
html=source.read_bytes().decode('utf-8')
url='https://investors.generalmills.com/press-releases/press-release-details/2020/General-Mills-Reports-Results-for-Fiscal-2020-and-Outlines-Fiscal-2021-Priorities/default.aspx'
cases=[]
for year in ('2020','2019'):
    receipt=bind_free_cash_flow(html,year,url,'USD')
    assert receipt['agrees_with_reported_fcf']
    correct=verify_proposal(receipt,receipt['exact_operands'],receipt['result'])
    assert correct['accepted']
    bad_inputs={key:str(Decimal(value).quantize(Decimal('1'))) for key,value in receipt['exact_operands'].items()}
    if year=='2020':
        bad_inputs={'cash_from_operations':'3700','capex_magnitude':'461'}
    bad_result=Decimal(bad_inputs['cash_from_operations'])-Decimal(bad_inputs['capex_magnitude'])
    rejected=verify_proposal(receipt,bad_inputs,str(bad_result))
    assert not rejected['accepted']
    cases.append(dict(fiscal_year=year,source_receipt=receipt,exact_control=correct,
        input_origin='HiREC Appendix F Table 23 reported operands' if year=='2020' else 'constructed adjacent-year rounding control',
        proposed_operands=bad_inputs,proposed_result=str(bad_result),verification=rejected,
        absolute_error_million=str(abs(bad_result-Decimal(receipt['result'])))))
report=dict(kind='published_failure_case_source_bound_arithmetic',
    paper='https://arxiv.org/html/2505.20368#A6',paper_section='Appendix F, Generation Failure Case, Table 23',
    not_full_hirec_reproduction=True,not_end_to_end_rag=True,no_llm_calls=True,
    production_workflow_enabled=False,original_13_document_corpus_unchanged=True,
    facts='Issuer table provides both operands and reported FCF; baseline is re-execution of reported operands, not a new model trial.',
    cases=cases,summary=dict(published_failure_cases_corrected=1,adjacent_constructed_cases=1,
        exact_controls_accepted=sum(c['exact_control']['accepted'] for c in cases),
        rounded_operand_proposals_rejected=sum(not c['verification']['accepted'] for c in cases)),
    code_hashes={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__).resolve(),ROOT/'finance-rag/verification/operand_binding.py']})
out=source.parents[1]/datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ');out.mkdir()
(out/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(dict(output=str(out),summary=report['summary'],published_case=cases[0]),indent=2))
