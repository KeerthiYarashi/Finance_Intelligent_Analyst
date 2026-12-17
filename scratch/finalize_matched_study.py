"""One-shot local completion worker for this run and its human-review dependency.

No model calls, auto-approval labels, external publishing or notifications.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--study',type=Path,required=True)
    parser.add_argument('--pid',type=int)
    parser.add_argument('--max-hours',type=float,default=24)
    args=parser.parse_args();study=args.study.resolve()
    started=time.monotonic();provisional=False;last_signature=None
    while time.monotonic()-started<args.max_hours*3600:
        raw=list((study/'live').glob('Q*.json'))
        events=[]
        try:
            events=[json.loads(p.read_text()) for p in sorted((study/'human_reviews').glob('*.json'))]
        except json.JSONDecodeError:
            time.sleep(2);continue
        refs={e['id']:e for e in events if e.get('stage')=='reference'}
        answers={(e['id'],e.get('blind_label')):e for e in events if e.get('stage')=='answer'}
        accepted=sum(e.get('decision')=='accept' and e.get('source_checked') is True for e in refs.values())
        status={'status':'executing' if len(raw)<60 else 'awaiting_human_review',
                'execution_records':len(raw),'required_execution_records':60,
                'accepted_reference_reviews':accepted,'required_reference_reviews':20,
                'blinded_answer_reviews':len(answers),'required_answer_reviews':60,
                'paper_superiority_established':False}
        if args.pid and len(raw)<60:
            import psutil
            if not psutil.pid_exists(args.pid):status['status']='execution_incomplete_resume_required'
        signature=(len(raw),len(events),accepted)
        if len(raw)==60 and (not provisional or signature!=last_signature):
            publication=accepted==20 and len(answers)==60
            command=[sys.executable,str(ROOT/'scratch/score_matched_study.py'),'--study',str(study)]
            if publication:command.append('--publication')
            completed=subprocess.run(command,cwd=ROOT,text=True,capture_output=True)
            if completed.returncode==0:
                receipt=json.loads(completed.stdout)
                status['report_directory']=receipt['output']
                provisional=True
                if publication:status['status']='human_reviewed_development_report_ready'
            else:
                status.update(status='report_export_failed',export_return_code=completed.returncode)
                (study/'completion_export_error.log').write_text(completed.stderr,encoding='utf-8')
        if status.get('report_directory') is None and (study/'completion_status.json').exists():
            prior=json.loads((study/'completion_status.json').read_text())
            if prior.get('report_directory'):status['report_directory']=prior['report_directory']
        tmp=study/'completion_status.partial'
        tmp.write_text(json.dumps(status,indent=2),encoding='utf-8');tmp.replace(study/'completion_status.json')
        last_signature=signature
        if status['status'] in ('human_reviewed_development_report_ready','execution_incomplete_resume_required','report_export_failed'):
            print(json.dumps(status),flush=True);return
        time.sleep(10)
    print('Worker time limit reached; raw traces and reviews preserved.',flush=True)


if __name__=='__main__':main()
