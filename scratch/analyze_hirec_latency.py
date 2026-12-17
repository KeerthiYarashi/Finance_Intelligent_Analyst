"""Aggregate paired development runs without treating answer presence as accuracy."""
import argparse
import json
from pathlib import Path
from statistics import mean


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('before', type=Path)
    parser.add_argument('after', type=Path)
    parser.add_argument('--graph-observed-unavailable', action='store_true',
                        help='Annotate a separately measured unavailable graph connection')
    args = parser.parse_args()
    summaries = [json.loads((p/'summary.json').read_text()) for p in (args.before, args.after)]
    old, new = [s['manifest'] for s in summaries]
    for key in ('benchmark_sha256', 'corpus_sha256', 'provider', 'model', 'temperature',
                'context_budget', 'call_budget', 'max_completion_tokens', 'memory_regime'):
        if old[key] != new[key]:
            raise ValueError('Unmatched comparison field: ' + key)
    aggregates = []
    for summary in summaries:
        systems = {}
        for name in sorted({r['system'] for r in summary['rows']}):
            rows = [r for r in summary['rows'] if r['system'] == name]
            costs = [r['standard_list_price_estimate_usd'] for r in rows]
            systems[name] = dict(
                requests=len(rows), errors=sum(bool(r.get('error')) for r in rows),
                abstentions=sum(r.get('abstained') is True for r in rows),
                mean_latency_seconds=mean(r['latency_seconds'] for r in rows),
                total_inference_estimate_usd=sum(costs) if all(c is not None for c in costs) else None,
                input_tokens=sum(r['input_tokens'] for r in rows),
                output_tokens=sum(r['output_tokens'] for r in rows),
                model_calls=sum(r['model_calls'] for r in rows))
        aggregates.append(systems)
    previous, current = [a['v1']['mean_latency_seconds'] for a in aggregates]
    report = dict(kind='development_latency_diagnostics', before=str(args.before), after=str(args.after),
                  aggregates=aggregates, v1_mean_latency_reduction_percent=100*(previous-current)/previous,
                  graph_connection_observed_available=False if args.graph_observed_unavailable else None,
                  graph_effectiveness_evaluated=False if args.graph_observed_unavailable else None,
                  independent_accuracy_evaluated=False,
                  paper_superiority_established=False)
    target = args.after/'latency_comparison.json'
    with target.open('x', encoding='utf-8') as stream:
        json.dump(report, stream, indent=2)
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
