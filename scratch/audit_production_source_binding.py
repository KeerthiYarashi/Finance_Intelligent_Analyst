"""Compare old/new memory reads and operand execution on frozen source facts.

Local constructed component study; no LLM calls or production database writes.
"""
import copy
import datetime
from decimal import Decimal
import hashlib
import importlib.util
import itertools
import json
from pathlib import Path
import re
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'finance-rag')]
from orchestration.company_memory import CompanyMemory
from orchestration.financial_facts import source_hash,FACT_POLICY_VERSION
from orchestration.calculator import PythonCalculator
from verification.financial_calculation import calculate_with_sources


class SnapshotMemoryDB:
    def __init__(self, chunks, record):self.chunks=chunks;self.record=record;self.sql=[]
    def get_connection(self):return self
    def cursor(self):return self
    def close(self):pass
    def execute(self,sql,args):
        assert sql.lstrip().startswith('SELECT')
        self.sql.append(sql)
    def fetchall(self):return [copy.deepcopy(self.record)]
    def get_chunks_by_evidence_ids(self,workspace_id,company_id,ids):
        return [copy.deepcopy(c) for c in self.chunks if c.get('workspace_id')==workspace_id
            and c.get('company_id')==company_id and set(ids)&set(c.get('evidence_ids',[]))]


def main():
    study=ROOT/'eval_artifacts/research_studies/20261018T225157518299Z'
    chunks=json.loads((study/'frozen_corpus.json').read_text())['chunks']
    receipts=json.loads((ROOT/'eval_artifacts/raw/source_graph_backfill/20261018T204741825585Z/candidate_receipts.json').read_text())
    old_path=study/'original_code_snapshot/finance-rag/orchestration/company_memory.py'
    spec=importlib.util.spec_from_file_location('preserved_memory_before_reuse_checks',old_path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    rows=[]
    for index,fact in enumerate(receipts):
        source=next(copy.deepcopy(c) for c in chunks if fact['evidence_id'] in c.get('evidence_ids',[])
                    and c['document_id']==fact['document_id'])
        value=Decimal(fact['value']);per_share=fact['unit']=='per_share'
        amount=value if per_share else value/Decimal(10**9)
        answer=f"{fact['period']} {fact['metric']} was ${amount}"+('' if per_share else ' billion')+'.'
        tmp=SnapshotMemoryDB([source],{})
        decision=CompanyMemory(tmp).check_admission('workspace_default','microsoft',
            f"What was {fact['metric']} in {fact['period']}?",
            dict(answer=answer,validation={'status':'PASS'},sources=[source],abstained=False))
        assert decision['accepted'],decision
        record=dict(memory_id=f'm_{index}',memory_type='PERIOD_VALUE',metric=fact['metric'],period=fact['period'],
            value=decision['fact']['quantity']['raw'],source_evidence_ids=source['evidence_ids'],
            source_document_ids=[source['document_id']],source_hashes=[source_hash(source)],
            metadata={'admission_policy':FACT_POLICY_VERSION})
        revised=copy.deepcopy(source)
        revised['content']=revised['content'].replace(fact['quote'],re.sub(r'\$([\d,.]+)',
            lambda m:'$'+str(Decimal(m[1].replace(',',''))+Decimal('1.23')),fact['quote'],count=1))
        assert revised['content']!=source['content']
        for kind,current,expected in [('unchanged',[source],True),('revised',[revised],False),('deleted',[],False)]:
            db=SnapshotMemoryDB(current,record)
            query=f"What was {fact['metric']} in {fact['period']}?"
            old=module.CompanyMemory(db).get_relevant_memory('workspace_default','microsoft',query)
            new=CompanyMemory(db).get_relevant_memory('workspace_default','microsoft',query)
            rows.append(dict(fact=index,kind=kind,expected_reuse=expected,previous_reused=old['hit'],
                revised_reused=new['hit'],source_evidence_id=fact['evidence_id'],
                diagnostics=new.get('reuse_diagnostics')))
    arithmetic=[]
    rev={(r['period']):r for r in receipts if r['metric']=='revenue'}
    for year in ('FY25','FY26'):
        for p1,p2 in itertools.combinations([year+'Q'+str(q) for q in range(1,5)],2):
            pair=[rev[p1],rev[p2]];sources=[];inputs={}
            for key,fact in zip(('old','new'),pair):
                source=next(copy.deepcopy(c) for c in chunks if fact['evidence_id'] in c.get('evidence_ids',[])
                            and fact['document_id']==c['document_id'])
                sources.append(source)
                amount=Decimal(fact['value'])/Decimal(10**9)
                inputs[key]=dict(value_str=f'${amount.quantize(Decimal(1))} billion',evidence_id=fact['evidence_id'],
                                 metric='revenue',period=fact['period'])
            plan=dict(operation='percentage_change',inputs=inputs)
            old=PythonCalculator().calculate(plan)
            new=calculate_with_sources(PythonCalculator(),plan,sources,f'What was revenue growth from {p1} to {p2}?')
            expected=(Decimal(pair[1]['value'])-Decimal(pair[0]['value']))/Decimal(pair[0]['value'])*100
            arithmetic.append(dict(periods=[p1,p2],expected_from_reported_prose=str(expected),
                previous_result=old.get('result'),revised_result=new.get('result'),revised_status=new['status'],
                revised_reason=new.get('reason'),
                previous_exact=abs(Decimal(str(old['result']))-expected)<Decimal('0.000000001'),
                revised_exact=new['status']=='SUCCESS' and abs(Decimal(new['exact_result'])-expected)<Decimal('0.000000001')))
    summary=dict(memory_reads={name:dict(
        stale_reused=sum(r[name+'_reused'] for r in rows if not r['expected_reuse']),stale_cases=74,
        valid_reused=sum(r[name+'_reused'] for r in rows if r['expected_reuse']),valid_cases=37)
        for name in ('previous','revised')},
        operand_rounding_cases=dict(total=len(arithmetic),previous_exact=sum(r['previous_exact'] for r in arithmetic),
            revised_exact=sum(r['revised_exact'] for r in arithmetic)))
    summary['operand_rounding_cases']['revised_guarded_refusals']=sum(r['revised_status']!='SUCCESS' for r in arithmetic)
    out=ROOT/'eval_artifacts/raw/production_source_binding'/datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out.mkdir(parents=True)
    report=dict(kind='constructed_production_policy_comparison',no_llm_calls=True,no_database_writes=True,
        not_end_to_end_quality=True,not_held_out=True,old_memory_source=str(old_path),
        summary=summary,memory_cases=rows,arithmetic_cases=arithmetic,
        limitations=['In-memory source snapshots and stored-record fixtures; not a transactional PostgreSQL lifecycle test.',
            'Financial revisions and operand rounding are constructed, not independent natural-error samples.',
            'Arithmetic reference uses the reported prose precision, not higher-precision table gold.',
            'This does not establish superiority over a published system or final QA improvement.'],
        code_hashes={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in (
            Path(__file__).resolve(),ROOT/'finance-rag/orchestration/company_memory.py',
            ROOT/'finance-rag/verification/financial_calculation.py',old_path)})
    (out/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(dict(output=str(out),summary=summary),indent=2))


if __name__=='__main__':main()
