"""Independent metrics for matched research runs, not production-validator scores.

Answer judgments are external review labels. Retrieval uses annotated evidence
sets, never filenames or numeric substring matches. Missing fields stay unknown.
"""
from decimal import Decimal
import random
import statistics


def rate(numerator, denominator):
    return numerator / denominator if denominator else None


def evidence_ids(chunks):
    return {eid for c in chunks for eid in c.get('evidence_ids', [])}


def fact_covered(fact, ids):
    # Each list is a sufficient evidence set; alternatives represent distinct
    # ways to establish the fact. An empty set must never count as coverage.
    return any(bool(alternative) and set(alternative).issubset(ids)
               for alternative in fact.get('evidence_sets', []))


def retrieval_metrics(reference, trace, k):
    facts = reference.get('required_facts') or []
    candidates = trace.get('retrieved_candidates')
    if not facts or candidates is None:
        return None
    top = evidence_ids(candidates[:k])
    relevant = {eid for f in facts for alt in f['evidence_sets'] for eid in alt}
    first = next((rank for rank, chunk in enumerate(candidates, 1)
                  if relevant.intersection(chunk.get('evidence_ids', []))), None)
    return {'fact_recall_at_k': sum(fact_covered(f, top) for f in facts) / len(facts),
            'evidence_hit_at_k': float(bool(relevant & top)),
            'complete_fact_coverage_at_k': float(all(fact_covered(f, top) for f in facts)),
            'mrr': 1 / first if first else 0.0}


def request_cost(trace, prices):
    """Provider inference cost under an explicit versioned price schedule.

    Not infrastructure cost. Failed calls lacking billed usage make total cost
    unknown. Cache discounts require an explicit reported cached token count.
    """
    calls = (trace.get('usage') or {}).get('calls')
    if calls is None:
        return None
    total = Decimal(0)
    for call in calls:
        if call.get('status') != 'success':
            return None
        if any(call.get(key) is None for key in ('input_tokens', 'output_tokens')):
            return None
        key = f"{call.get('provider')}/{call.get('model')}"
        schedule = prices.get('models', {}).get(key)
        if not schedule:
            return None
        input_rate = Decimal(str(schedule['input_per_million_usd']))
        output_rate = Decimal(str(schedule['output_per_million_usd']))
        if 'cached_input_per_million_usd' in schedule:
            cached = call.get('cached_input_tokens')
            if cached is None:
                return None
            if cached > call['input_tokens']:
                raise ValueError('Cached token count exceeds total input count')
            total += Decimal(cached) * Decimal(str(schedule['cached_input_per_million_usd']))
        else:
            cached = 0
        total += Decimal(call['input_tokens'] - cached) * input_rate
        total += Decimal(call['output_tokens']) * output_rate
    return float(total / 1_000_000)


def validate_benchmark(benchmark, publication=False):
    problems = []
    if publication and benchmark.get('review_status') != 'human_verified':
        problems.append('Benchmark ground truth is not human_verified')
    items = benchmark.get('items') or []
    if not items:
        problems.append('No research-schema items; legacy proposed questions require explicit conversion/review')
    seen = set()
    for item in items:
        qid = item.get('id')
        if not qid or qid in seen:
            problems.append(f'Missing or duplicate question id: {qid}')
        seen.add(qid)
        if not isinstance(item.get('answerable'), bool):
            problems.append(f'{qid}: missing answerability label')
        if publication and not item.get('reviewed_by'):
            problems.append(f'{qid}: missing reference reviewer')
        if item.get('answerable'):
            facts = item.get('required_facts') or []
            if not facts:
                problems.append(f'{qid}: no required facts')
            for fact in facts:
                if not fact.get('evidence_sets') or any(not alt for alt in fact['evidence_sets']):
                    problems.append(f'{qid}: empty sufficient evidence set')
    return problems


def summarize(benchmark, traces, judgments, prices=None, k=10, publication=False):
    problems = validate_benchmark(benchmark, publication)
    if problems:
        raise ValueError('; '.join(problems))
    references = {item['id']: item for item in benchmark['items']}
    by_id = {}
    for trace in traces:
        qid = trace['id']
        if qid in by_id or qid not in references:
            raise ValueError(f'Duplicate or unrecognized trace: {qid}')
        by_id[qid] = trace
    if set(by_id) != set(references):
        raise ValueError('Incomplete run; missing execution records cannot be silently excluded')
    rows = []
    for qid, reference in references.items():
        trace = by_id[qid]
        judgment = judgments.get(qid)
        if publication and (not judgment or judgment.get('review_status') != 'human_verified'
                            or not judgment.get('reviewed_by')):
            raise ValueError(f'{qid}: missing independent human-reviewed answer judgment')
        if judgment is not None:
            for field in ('correct', 'supported', 'wrong_period', 'wrong_unit'):
                if not isinstance(judgment.get(field), bool):
                    raise ValueError(f'{qid}: incomplete judgment field {field}')
        abstained = trace.get('abstained')
        error = bool(trace.get('error'))
        if not error and not isinstance(abstained, bool):
            raise ValueError(f'{qid}: missing explicit abstention flag')
        # Execution failures count as unsuccessful, not as false abstentions.
        success = bool(not error and not abstained and reference['answerable'] and judgment
                       and judgment['correct'] and judgment['supported'])
        retrieval = retrieval_metrics(reference, trace, k)
        memory = trace.get('memory_events')
        for event in memory or []:
            if not isinstance(event.get('expected_valid'), bool) or event.get('action') not in ('admit', 'reuse'):
                raise ValueError(f'{qid}: memory event requires independent expected_valid and action')
        rows.append({'id': qid, 'cluster': reference.get('conversation_id', qid),
                     'answerable': reference['answerable'], 'execution_error': error,
                     'answered': not error and abstained is False,
                     'false_abstention': not error and reference['answerable'] and abstained is True,
                     'supported_correct': success if judgment is not None or error else None,
                     'wrong_period': judgment['wrong_period'] if judgment else None,
                     'wrong_unit': judgment['wrong_unit'] if judgment else None,
                     'unsupported': not judgment['supported'] if judgment and not abstained and not error else None,
                     'retrieval': retrieval, 'latency_seconds': trace.get('latency_seconds'),
                     'input_tokens': (trace.get('usage') or {}).get('input_tokens'),
                     'output_tokens': (trace.get('usage') or {}).get('output_tokens'),
                     'cost_usd': request_cost(trace, prices or {}), 'memory_events': memory})
    answerable = [r for r in rows if r['answerable']]
    answered = [r for r in rows if r['answered']]
    quality_known = all(r['supported_correct'] is not None for r in answerable)
    correct = sum(r['supported_correct'] is True for r in answerable) if quality_known else None
    def known_mean(values):
        return statistics.mean(values) if values and all(v is not None for v in values) else None
    def known_sum(values):
        return sum(values) if values and all(v is not None for v in values) else None
    total_cost = known_sum([r['cost_usd'] for r in rows])
    retr = [r['retrieval'] for r in answerable]
    admissions = [e for r in rows for e in (r['memory_events'] or []) if e['action'] == 'admit']
    reuses = [e for r in rows for e in (r['memory_events'] or []) if e['action'] == 'reuse']
    memory_known = all(r['memory_events'] is not None for r in rows)
    return {'evaluation_kind': 'independent_review_and_annotated_evidence', 'publication': publication,
            'questions': len(rows), 'answerable_questions': len(answerable),
            'execution_errors': sum(r['execution_error'] for r in rows),
            'supported_answer_accuracy': rate(correct, len(answerable)) if correct is not None else None,
            'false_abstention_rate': rate(sum(r['false_abstention'] for r in rows), len(answerable)),
            'wrong_period_rate_among_answers': known_mean([r['wrong_period'] for r in answered]),
            'wrong_unit_rate_among_answers': known_mean([r['wrong_unit'] for r in answered]),
            'unsupported_rate_among_answers': known_mean([r['unsupported'] for r in answered]),
            'fact_recall_at_k': known_mean([r['fact_recall_at_k'] if r else None for r in retr]),
            'complete_fact_coverage_at_k': known_mean([r['complete_fact_coverage_at_k'] if r else None for r in retr]),
            'mrr': known_mean([r['mrr'] if r else None for r in retr]), 'k': k,
            'incorrect_admission_rate': rate(sum(not e['expected_valid'] for e in admissions), len(admissions)) if memory_known else None,
            'stale_reuse_rate': rate(sum(e['stale'] for e in reuses), len(reuses))
                if memory_known and all(isinstance(e.get('stale'), bool) for e in reuses) else None,
            'mean_latency_seconds': known_mean([r['latency_seconds'] for r in rows]),
            'total_input_tokens': known_sum([r['input_tokens'] for r in rows]),
            'total_output_tokens': known_sum([r['output_tokens'] for r in rows]),
            'total_inference_cost_usd': total_cost,
            'cost_per_supported_correct_answer_usd': rate(total_cost, correct) if total_cost is not None and correct is not None else None,
            'pending_answer_reviews': sum(r['supported_correct'] is None for r in rows), 'rows': rows}


def paired_accuracy_interval(baseline, revised, samples=2000, seed=42):
    """Cluster bootstrap over conversations; interval is evidence, not a guarantee."""
    def rows(report):
        return {r['id']: r for r in report['rows'] if r['answerable']}
    a, b = rows(baseline), rows(revised)
    if set(a) != set(b) or not a:
        raise ValueError('Comparison needs identical non-empty answerable question sets')
    if any(a[q]['supported_correct'] is None or b[q]['supported_correct'] is None for q in a):
        raise ValueError('Independent answer judgments must be complete')
    clusters = {}
    for q in a:
        if a[q]['cluster'] != b[q]['cluster']:
            raise ValueError('Conversation clustering differs between systems')
        clusters.setdefault(a[q]['cluster'], []).append(q)
    if len(clusters) < 2:
        return {'delta': None, 'ci95': None, 'status': 'insufficient_independent_clusters'}
    keys, rng = list(clusters), random.Random(seed)
    differences = []
    for _ in range(samples):
        ids = [q for key in rng.choices(keys, k=len(keys)) for q in clusters[key]]
        differences.append(sum(int(b[q]['supported_correct']) - int(a[q]['supported_correct']) for q in ids) / len(ids))
    differences.sort()
    return {'delta': sum(int(b[q]['supported_correct']) - int(a[q]['supported_correct']) for q in a) / len(a),
            'ci95': [differences[int(samples * .025)], differences[min(samples - 1, int(samples * .975))]],
            'clusters': len(clusters), 'bootstrap_samples': samples}
