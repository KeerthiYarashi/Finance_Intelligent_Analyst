"""Preserve six selected experiment inputs for real RAGAS evaluation."""
import datetime
import hashlib
import json
from pathlib import Path
from scratch.experiment_workspace import ROOT,catalog,discover,read


def main():
    target=ROOT/'eval_artifacts/ragas_workspace'/datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    (target/'live').mkdir(parents=True)
    benchmark=ROOT/'eval_artifacts/research_studies/20261018T225157518299Z/benchmark_proposed.json'
    (target/'benchmark_proposed.json').write_bytes(benchmark.read_bytes())
    groups={g['id']:g for g in discover()}
    records=[]
    for run in catalog()['runs']:
        g=groups.get(run['id'])
        if not g:continue
        for path in g['files']:
            raw=read(path)
            sources=raw.get('sources',raw.get('reranked_top4',raw.get('reranked_chunks',[]))) or []
            exact=all(isinstance(s.get('content'),str) and bool(s['content'].strip()) for s in sources) and bool(sources)
            # Snippets/filenames never substitute for the complete supplied context.
            trace={**raw,'id':raw.get('id',raw.get('question_id')),
                'answer':raw.get('answer',raw.get('generated_answer','')),
                'sources':sources if exact else [],'full_context_unavailable':not exact,
                'original_trace_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
                'original_trace':str(path.relative_to(ROOT))}
            dest=target/'live'/f'{trace["id"]}_{g["arm"]}.json'
            dest.write_text(json.dumps(trace,indent=2),encoding='utf-8')
        records.append({'workspace_id':run['id'],'system':g['arm'],'name':run['name']})
    pointer={'study':str(target.relative_to(ROOT)),'systems':records,
             'reference_limitations':'Proposed references; Q13 wording and alternative evidence mappings need review. Short references may penalize extra supported claims in factual correctness.'}
    (target/'workspace_manifest.json').write_text(json.dumps(pointer,indent=2),encoding='utf-8')
    (ROOT/'eval_artifacts/workspace_ragas_current.json').write_text(json.dumps(pointer,indent=2),encoding='utf-8')
    print(target)
    print('Systems:', ' '.join(r['system'] for r in records))


if __name__=='__main__':main()
