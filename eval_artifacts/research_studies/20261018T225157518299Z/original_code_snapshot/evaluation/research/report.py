"""Score externally reviewed traces or check benchmark readiness, without API calls."""
import argparse
import json
from pathlib import Path

from evaluation.research.metrics import summarize, validate_benchmark, paired_accuracy_interval

MATCH_FIELDS = ('benchmark_sha256', 'corpus_sha256', 'provider', 'model', 'temperature',
                'context_budget', 'call_budget', 'split', 'memory_regime')


def check_matched(a, b):
    missing = [key for key in MATCH_FIELDS if a.get(key) is None or b.get(key) is None]
    mismatch = [key for key in MATCH_FIELDS if a.get(key) != b.get(key)]
    if missing or mismatch:
        raise ValueError(f'Comparison is not matched: missing={missing}, different={mismatch}')


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--benchmark', required=True)
    parser.add_argument('--traces', help='JSON object with manifest and records')
    parser.add_argument('--judgments')
    parser.add_argument('--prices')
    parser.add_argument('--baseline-report')
    parser.add_argument('--output', required=True)
    parser.add_argument('--publication', action='store_true')
    parser.add_argument('--k', type=int, default=10)
    args = parser.parse_args()
    benchmark = read(args.benchmark)
    if args.k < 1:
        parser.error('k must be positive')
    if not args.traces:
        problems = validate_benchmark(benchmark, publication=args.publication)
        report = {'kind': 'readiness_audit', 'ready': not problems, 'problems': problems,
                  'source_metadata': benchmark.get('metadata'), 'benchmark': args.benchmark}
    else:
        bundle = read(args.traces)
        report = summarize(benchmark, bundle['records'], read(args.judgments) if args.judgments else {},
                           read(args.prices) if args.prices else {}, args.k, args.publication)
        report['manifest'] = bundle['manifest']
        if args.baseline_report:
            baseline = read(args.baseline_report)
            check_matched(baseline['manifest'], report['manifest'])
            report['paired_supported_accuracy'] = paired_accuracy_interval(baseline, report)
    target = Path(args.output)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open('x', encoding='utf-8') as file:
        json.dump(report, file, indent=2)
    print(target)
    if report.get('kind') == 'readiness_audit':
        print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
