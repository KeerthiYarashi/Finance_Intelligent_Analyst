"""Export observed results, missing-data provenance, and component audit receipts."""
import json
from pathlib import Path
from scratch.experiment_workspace import ROOT, catalog, run_detail


def main():
    data=catalog()
    latest=next(r for r in data['runs'] if r['name'].startswith('Latest'))
    detail=run_detail(latest['id'])
    out=ROOT/'outputs/latest_rag_evaluation'
    out.mkdir(exist_ok=True)
    (out/'results.json').write_text(json.dumps({'catalog':data,'latest':detail},indent=2),encoding='utf-8')
    known=latest['confirmed_usage']
    incomplete=[t['id'] for t in detail['traces'] if not (t.get('usage') or {}).get('token_usage_complete')]
    rows=[('Saved responses',f"{latest['saved']}/{latest['total']}"),
        ('Status',latest['status']),('Automated fact-correct answers',latest['correct']),
        ('False abstentions',latest['false_abstentions']),
        ('Answer coverage',f"{latest['coverage']:.1%}"),('Answer precision',f"{latest['precision']:.1%}"),
        ('Mean elapsed latency including quota waits (s)',latest['wall_seconds']),
        ('Mean processing latency excluding recorded quota waits (s)',latest['service_seconds']),
        ('Usage-complete responses',f"{known['complete_response_receipts']}/{latest['saved']}"),
        ('Confirmed input tokens',known['input_tokens']),('Confirmed output tokens',known['output_tokens']),
        ('Confirmed successful-call API estimate (USD)',known['cost_usd'])]
    rows.extend((k,v) for k,v in latest['retrieval_telemetry'].items())
    lines=['# Latest financial RAG evaluation','',
        'Measurements from saved traces. Answer scores use the current automated legacy fact scorer and remain provisional; validator PASS is not an independent correctness judgment.','',
        '| Measurement | Observed result |','|---|---:|']
    lines.extend(f'| {k} | {v} |' for k,v in rows)
    lines += ['','## Per-question execution and usage','',
        '| Question | Execution | Input tokens | Output tokens | API estimate USD | Retrieval ms |',
        '|---|---|---:|---:|---:|---:|']
    for t in detail['traces']:
        show=lambda v:'Unknown' if v is None else str(v)
        lines.append(f"| {t['id']} | {'Error' if t['error'] else 'Saved'} | {show(t['input_tokens'])} | {show(t['output_tokens'])} | {show(t['cost_usd'])} | {show(t['retrieval']['retrieval_latency_ms'])} |")
    lines += ['','## Remaining measurement limits','',
        '- Historical rows cannot recover token receipts, indexed counts or separate dense/sparse counts that were not recorded. Fresh runs must be reported as new measurements.',
        ('- Incomplete usage receipts: '+', '.join(incomplete)+'. Successful-call totals exclude unknown failed-attempt charges.' if incomplete
         else '- Every saved response has a complete generation-usage ledger; deterministic answers made zero generation API calls.'),
        '- Preserved earlier attempts, if any, remain in attempt_history; their charges are not silently assigned to the new run.',
        '- This is a development benchmark, not a held-out publication benchmark.',
        '- Document Hit Rate and document MRR do not establish exact required-fact coverage or answer faithfulness.',
        '- Statement tools inspect original table/caption chunks separately from the LLM context budget. Per-answer tool receipts retain exact cells, periods and source hashes.',
        '- Q12 percentage normalization and Q16 answerability have documented rubric issues; the legacy scorer remains unchanged. See outputs/benchmark_label_review.md.',
        '- The separately user-reported Antigravity latency is not substituted into this instrumented run.',
        '- Constructed validation/admission and stale-memory tests are component evidence, not superiority over HiREC, FinSage, CRAG, Self-RAG or Zep.',
        '- The GPT-OSS cache probe did not report cached tokens; prompt-cache savings remain unconfirmed.','']
    (out/'report.md').write_text('\n'.join(lines),encoding='utf-8')
    print(out/'report.md')


if __name__=='__main__':main()
