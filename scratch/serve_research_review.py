"""Local-only human reference/answer review; never writes model approval labels."""
import argparse
import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import random
import uuid
from urllib.parse import unquote
from research_dashboard import dashboard
from experiment_workspace import catalog, run_detail

ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--study',type=Path,required=True)
    parser.add_argument('--port',type=int,default=8877)
    args=parser.parse_args()
    study=args.study.resolve()
    benchmark=json.loads((study/'benchmark_proposed.json').read_text())
    corpus=json.loads((study/'frozen_corpus.json').read_text())
    item_ids={i['id'] for i in benchmark['items']}
    by_eid={e['evidence_id']:e for e in corpus['evidence']}
    review_dir=study/'human_reviews';review_dir.mkdir(exist_ok=True)
    key_path=study/'blinding_key.json'
    if not key_path.exists():
        key={}
        for qid in sorted(item_ids):
            arms=['v1_hybrid','v1_graph','hirec_adaptation']
            random.SystemRandom().shuffle(arms)
            key[qid]={f'Response {n}':arm for n,arm in enumerate(arms,1)}
        with key_path.open('x',encoding='utf-8') as stream:json.dump(key,stream,indent=2)
    key=json.loads(key_path.read_text())
    origin=f'http://127.0.0.1:{args.port}'
    class Handler(BaseHTTPRequestHandler):
        def send(self,status,data,kind='application/json'):
            body=json.dumps(data).encode() if kind=='application/json' else data
            self.send_response(status);self.send_header('Content-Type',kind)
            self.send_header('Content-Length',str(len(body)))
            self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(body)
        def do_GET(self):
            path=unquote(self.path.split('?',1)[0])
            if path=='/':
                return self.send(200,(ROOT/'evaluation/research/dashboard.html').read_bytes(),'text/html; charset=utf-8')
            if path=='/workspace':
                return self.send(200,(ROOT/'evaluation/research/workspace.html').read_bytes(),'text/html; charset=utf-8')
            if path=='/experiments':
                return self.send(200,catalog())
            if path.startswith('/experiment/'):
                result=run_detail(path.rsplit('/',1)[-1])
                return self.send(200,result) if result else self.send(404,{'error':'Unknown experiment'})
            if path=='/evaluation':
                return self.send(200,dashboard(study))
            if path=='/ragas':
                result=study/'ragas'/'summary.json'
                return self.send(200,json.loads(result.read_text()) if result.exists() else {'status':'preparing','systems':[]})
            if path=='/review-page':
                return self.send(200,(ROOT/'evaluation/research/review.html').read_bytes(),'text/html; charset=utf-8')
            if path=='/data':
                events=[]
                for p in sorted(review_dir.glob('*.json')):
                    events.append(json.loads(p.read_text()))
                items=[]
                for item in benchmark['items']:
                    references={eid:by_eid[eid] for fact in item['required_facts'] for alt in fact['evidence_sets'] for eid in alt}
                    answers=[]
                    for blind,arm in key[item['id']].items():
                        file=study/'live'/f'{item["id"]}_{arm}.json'
                        if not file.exists():continue
                        trace=json.loads(file.read_text())
                        answers.append({'label':blind,'answer':trace.get('answer',''),'execution_error':bool(trace.get('error')),
                                        'sources':[{k:s.get(k) for k in ('document_id','page_start','content','evidence_ids')} for s in trace.get('sources',[])]})
                    items.append({**item,'reference_evidence':references,'answers':answers})
                return self.send(200,{'items':items,'reviews':events,'pdfs':{k:{'source_file':v['source_file']} for k,v in corpus['pdfs'].items()}})
            if path.startswith('/pdf/'):
                info=corpus['pdfs'].get(path[5:])
                if info:return self.send(200,Path(info['path']).read_bytes(),'application/pdf')
            self.send(404,{'error':'Not found'})
        def do_POST(self):
            if self.path=='/feedback':
                if self.headers.get('Origin')!=origin or self.headers.get('X-Research-Review')!='1':
                    return self.send(403,{'error':'Same-origin form required'})
                try:
                    length=int(self.headers.get('Content-Length','0'))
                    if not 0<length<16000:raise ValueError('Invalid feedback size')
                    data=json.loads(self.rfile.read(length))
                    run=run_detail(data.get('run_id'))
                    if not run or data.get('question_id') not in {t['id'] for t in run['traces']}:
                        raise ValueError('Choose a saved response')
                    if data.get('rating') not in ('useful','not_useful'):raise ValueError('Choose a rating')
                    note=str(data.get('note','')).strip()
                    if len(note)>4000:raise ValueError('Feedback is too long')
                    record=dict(run_id=run['id'],question_id=data['question_id'],rating=data['rating'],note=note,
                        kind='user_feedback_not_correctness_judgment',created_at=datetime.datetime.now(datetime.timezone.utc).isoformat())
                    folder=ROOT/'eval_artifacts/workspace_feedback';folder.mkdir(exist_ok=True)
                    with (folder/(uuid.uuid4().hex+'.json')).open('x',encoding='utf-8') as stream:
                        json.dump(record,stream,indent=2)
                    return self.send(200,{'saved':True,'used_as_human_accuracy':False})
                except (ValueError,TypeError,KeyError) as exc:
                    return self.send(400,{'error':str(exc)})
            if self.path!='/review' or self.headers.get('Origin')!=origin or self.headers.get('X-Research-Review')!='1':
                return self.send(403,{'error':'Same-origin review form required'})
            try:
                length=int(self.headers.get('Content-Length','0'))
                if not 0<length<64000:raise ValueError('Invalid review size')
                data=json.loads(self.rfile.read(length))
                if data.get('id') not in item_ids:raise ValueError('Unknown question')
                if len(str(data.get('reviewed_by','')).strip())<2:raise ValueError('Enter your name')
                if data.get('source_checked') is not True:raise ValueError('Check source evidence first')
                if data.get('stage')=='reference':
                    if data.get('decision') not in ('accept','needs_correction'):raise ValueError('Choose a decision')
                elif data.get('stage')=='answer':
                    if data.get('blind_label') not in key[data['id']]:raise ValueError('Unknown response')
                    if any(type(data.get(k)) is not bool for k in ('correct','supported','wrong_period','wrong_unit')):
                        raise ValueError('Answer every review field')
                else:raise ValueError('Unknown stage')
                data.update(reviewed_at_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                            review_status='human_verified' if data.get('decision','accept')=='accept' else 'needs_correction',
                            reviewer_role='human_project_reviewer',not_external_expert_certification=True)
                filename=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')+'_'+uuid.uuid4().hex+'.json'
                with (review_dir/filename).open('x',encoding='utf-8') as output:json.dump(data,output,indent=2)
                self.send(200,{'saved':True})
            except (ValueError,TypeError,KeyError) as exc:self.send(400,{'error':str(exc)})
    print('Review page:',origin,flush=True)
    ThreadingHTTPServer(('127.0.0.1',args.port),Handler).serve_forever()


if __name__=='__main__':main()
