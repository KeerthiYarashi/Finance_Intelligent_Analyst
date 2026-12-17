"""Freeze the 13-document study and make source-grounded human-review proposals."""
import datetime
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'finance-rag'))


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,default=str).encode()).hexdigest()


def main():
    from dotenv import load_dotenv
    load_dotenv(ROOT/'.env')
    from storage.postgres import PostgresStorage
    from graph.neo4j_client import Neo4jClient
    db=PostgresStorage()
    with db.get_connection() as conn:
        documents=conn.execute('SELECT * FROM documents WHERE workspace_id=%s AND company_id=%s ORDER BY document_id',('workspace_default','microsoft')).fetchall()
        evidence=conn.execute('SELECT * FROM evidence WHERE workspace_id=%s AND company_id=%s ORDER BY document_id,evidence_id',('workspace_default','microsoft')).fetchall()
        chunks=conn.execute('''SELECT chunk_id,document_id,workspace_id,company_id,content,evidence_ids,
            page_start,page_end,section,chunk_type,metadata FROM retrieval_chunks
            WHERE workspace_id=%s AND company_id=%s AND length(trim(content))>0 ORDER BY chunk_id''',('workspace_default','microsoft')).fetchall()
        vectors=conn.execute('''SELECT chunk_id,embedding::text AS embedding FROM retrieval_chunks
            WHERE workspace_id=%s AND company_id=%s AND embedding IS NOT NULL ORDER BY chunk_id''',('workspace_default','microsoft')).fetchall()
    if len(documents)!=13 or len({c['document_id'] for c in chunks})!=13:
        raise ValueError('Expected exactly 13 document identities')
    pdfs={}
    for d in documents:
        candidates=[p for p in (ROOT/'data/raw/v1').rglob('*.pdf') if p.name.lower()==Path(d['source_file']).name.lower()]
        if len(candidates)!=1:
            raise ValueError('Ambiguous or missing PDF for '+d['document_id'])
        p=candidates[0]
        pdfs[d['document_id']]={'path':str(p),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'source_file':p.name}
    client=Neo4jClient()
    if not client.is_available():
        raise RuntimeError('Healthy graph required for this study')
    with client.driver.session() as session:
        graph=session.run('''MATCH (c:Company {workspace_id:$ws,company_id:$co})-[:HAS_FACT]->(f:FinancialFact)
            -[:SUPPORTED_BY]->(e:Evidence)-[:FROM_DOCUMENT]->(d:Document)
            WHERE e.workspace_id=$ws AND e.company_id=$co AND d.workspace_id=$ws AND d.company_id=$co
            RETURN properties(f) AS fact,e.evidence_id AS evidence_id,d.document_id AS document_id
            ORDER BY f.id,e.evidence_id''',ws='workspace_default',co='microsoft').data()
    client.close()
    out=ROOT/'eval_artifacts/research_studies'/datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out.mkdir(parents=True,exist_ok=False)
    frozen={'documents':documents,'evidence':evidence,'chunks':chunks,'vectors':vectors,'graph':graph,'pdfs':pdfs}
    (out/'frozen_corpus.json').write_text(json.dumps(frozen,default=str),encoding='utf-8')
    by_doc={}
    for e in evidence:
        by_doc.setdefault(e['document_id'],[]).append(e)
    def matches(doc,*patterns):
        return [e for e in by_doc[doc] if e.get('content') and all(re.search(p,e['content'],re.I) for p in patterns)]
    def fact(label,doc,*patterns):
        found=matches(doc,*patterns)
        if not found:
            raise ValueError('No source for '+label)
        return {'description':label,'evidence_sets':[[e['evidence_id']] for e in found]}
    qdocs={i:f'msft_fy26_q{i}_earnings' for i in range(1,5)}
    def f(label,q,*patterns): return fact(label,qdocs[q],*patterns)
    specs={
      'Q01':[f('Q4 FY26 total revenue: $90,007 million; rounded $90.0 billion accepted',4,r'90[,.]0(?:07)?|90\.0',r'revenue')],
      'Q02':[f('Q2 FY26 GAAP net income: $38,458 million',2,r'38,458',r'net income')],
      'Q03':[f('Q2 shareholder returns total $12.7 billion, dividends plus repurchases',2,r'12\.7',r'dividends',r'repurchase')],
      'Q04':[f('Full-year FY26 revenue $331,839 million; do not substitute Q4 revenue',4,r'331,839|331\.8',r'revenue')],
      'Q05':[f('AI annual revenue run rate $37 billion, reported in Q3 FY26; identify period',3,r'37 billion',r'annual revenue run rate')],
      'Q07':[f('Q4 FY26 revenue growth 18% year over year',4,r'revenue',r'18%',r'90,007|90\.0')],
      'Q09':[f('Latest indexed quarter is Q4 FY26, revenue $90,007 million',4,r'revenue',r'90,007|90\.0')],
      'Q10':[f('Compare $90,007M Q4 FY26 to $76,441M Q4 FY25: +$13,566M, about 17.75% (reported 18%)',4,r'90,007',r'76,441',r'revenue')],
      'Q11':[f('Q3 Intelligent Cloud +30%; compare all reportable segments, not Azure product growth',3,r'Revenue in Intelligent Cloud',r'30%'),f('Q3 Productivity and Business Processes +17%',3,r'Revenue in Productivity',r'17%'),f('Q3 More Personal Computing -1%',3,r'Revenue in More Personal',r'decreased 1%')],
      'Q12':[f('Q4 FY26 Windows OEM and Devices revenue DECREASED 7%; legacy +6% is incorrect',4,r'Windows OEM and Devices',r'decreased 7%|\(7\)%')],
      'Q13':[f('Management discusses cloud/AI infrastructure, solutions and business opportunity; supported paraphrase accepted',3,r'said Satya Nadella',r'AI')],
      'Q14':[f('Cyberattacks/security vulnerabilities can reduce revenue or increase costs/liability',1,r'cyberattacks',r'vulnerabilities'),f('Intense market competition can harm results',1,r'intense competition')],
      'Q15':[f('Summary: Q4 revenue $90.0B',4,r'Revenue was \$90\.0'),f('Summary: revenue growth 18%',4,r'Revenue was \$90\.0',r'18%'),f('Summary: at least one supported cloud or segment highlight, e.g. cloud revenue $59.3B',4,r'Microsoft Cloud revenue was \$59\.3')],
      'Q16':[fact('YES: FY25 annual report includes $0.83 dividends with record dates (e.g. November 21, 2024); old unanswerable label invalid for 13 docs','msft_fy25_annual_annual',r'Record Date',r'Dividend Per Share',r'November 21, 2024')],
      'Q20':[f('Latest quarter Q4 FY26 GAAP net income $35,766 million ($35.8B rounded)',4,r'35,766',r'net income')],
    }
    income=[37961,38275,38398,40603]
    revenue=[77673,81273,82886,90007]
    specs['Q06']=[]
    specs['Q08']=[]
    net=[27747,38458,31778,35766]
    for i,(op,rev,ni) in enumerate(zip(income,revenue,net),1):
        specs['Q06'].append(f(f'Q{i} FY26 operating margin: {op:,}/{rev:,} = {100*op/rev:.3f}%; explain declining sequence',i,format(op,','),format(rev,','),r'operating income',r'revenue'))
        specs['Q08'].append(f(f'Q{i} FY26 GAAP net income ${ni:,}M; Q2 is maximum',i,format(ni,','),r'net income'))
    legacy=json.loads((ROOT/'results/v0/evaluation_dataset.json').read_text())
    items=[]
    for q in legacy:
        qid=q['question_id']
        answerable=qid not in ('Q17','Q18','Q19')
        reference=q['expected_answer']
        note='Preserved legacy reference; exact evidence and rubric require human review.'
        if qid=='Q12':
            reference='Windows OEM and Devices revenue decreased 7% in Q4 FY26.'
            note='Proposed correction: original +6% contradicts the source.'
        elif qid=='Q16':
            reference='Yes. The FY25 annual report lists $0.83 per-share dividends and record dates, including November 21, 2024.'
            note='Proposed answerability correction: expanded corpus includes annual dividend table.'
        elif qid=='Q19':
            reference='Clarify the metric and reporting period; alternatively explicitly assume total revenue and latest indexed quarter Q4 FY26, then cite reported 18% YoY.'
            note='Ambiguous question: proposed clarification case, excluded from answerable-only denominator. Human reviewer must adjudicate policy.'
        elif qid=='Q06':
            reference='; '.join(f'Q{i}: {100*op/rev:.2f}%' for i,(op,rev) in enumerate(zip(income,revenue),1))+'. Decreasing each quarter.'
        items.append({'id':qid,'question':q['question'],'category':q['category'],'answerable':answerable,
                      'reference_answer':reference,'legacy_reference':q,'audit_note':note,
                      'required_facts':specs.get(qid,[]),'split':'historical_development_retest',
                      'review_status':'pending_human_review','reviewed_by':None})
    benchmark={'review_status':'pending_human_review','items':items,
               'metadata':{'not_held_out':True,'corpus_documents':13,'source':'Original 20 questions; source-audited proposed corrections; no model outputs inspected for this run',
                           'minimum_support':'Values, fiscal periods, units and cited passages; qualitative supported paraphrases accepted',
                           'ambiguous_question_policy':'Q19 clarification or explicit stated assumption, human adjudication required'}}
    (out/'benchmark_proposed.json').write_text(json.dumps(benchmark,indent=2),encoding='utf-8')
    manifest={'corpus_sha256':digest(frozen),'benchmark_sha256':digest(items),'questions_sha256':digest([(i['id'],i['question']) for i in items]),
              'documents':13,'chunks':len(chunks),'evidence':len(evidence),'vectors':len(vectors),
              'graph_sha256':digest(graph),'graph_links':len(graph),'split':'historical_development_retest',
              'review_status':'pending_human_review','full_public_paper_reproduction':False}
    (out/'study_manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    print(out,flush=True)


if __name__=='__main__':main()
