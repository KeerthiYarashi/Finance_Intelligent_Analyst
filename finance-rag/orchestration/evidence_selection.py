"""Select hybrid and graph evidence together without privileging its origin."""
import re
import logging
from orchestration.fiscal_periods import contains_period, extract_fiscal_periods
from orchestration.document_scope import filter_document_scope


def select_evidence(candidates, question, analysis, top_k=4):
    candidates = filter_document_scope(candidates, analysis)
    broad_file_comparison = (analysis.get('requires_multi_document') and analysis.get('document_ids')
                             and not analysis.get('target_metrics'))
    if analysis.get('is_summary') or analysis.get('query_type') == 'SUMMARY' or broad_file_comparison:
        return select_summary_evidence(candidates, top_k=max(top_k, 8),
                                       require_financial=not bool(analysis.get('document_ids')))
    periods = analysis.get("fiscal_periods") or []
    broad = bool(analysis.get("requires_multi_document")) or bool(
        re.search(r"\bsummarize\b|\ball four\b|\beach quarter\b", question, re.I)
    )
    limit = max(top_k, 8) if broad else top_k
    terms = set(re.findall(r"[a-z]+", question.lower())) - {
        "what", "was", "the", "in", "of", "for", "and", "did", "how",
        "microsoft", "s", "fy", "q", "quarter", "total", "latest", "most", "recent",
    }
    ranked = []
    seen = set()
    for index, chunk in enumerate(candidates):
        key = chunk.get("chunk_id")
        if key in seen:
            continue
        seen.add(key)
        content = chunk.get("content", "")
        doc = chunk.get("document_id", "")
        text = doc + " " + content
        overlap = len(terms & set(re.findall(r"[a-z]+", content.lower()))) / max(len(terms), 1)
        period_score = sum(contains_period(text, p) for p in periods) / max(len(periods), 1)
        authority = 0.15 if "earnings" in doc or "annual" in doc else 0.0
        score = 2 * overlap + 2 * period_score + authority + 0.1 / (index + 1)
        ranked.append((score, index, chunk, extract_fiscal_periods(text)))
    selected = []
    represented = set()
    while ranked and len(selected) < limit:
        # Reward new requested quarters for comparisons, without rewarding unrelated years.
        requested = set().union(*(extract_fiscal_periods(p) for p in periods)) if periods else set()
        best = max(ranked, key=lambda r: (r[0] + (0.5 * len((r[3] & requested) - represented) if broad else 0), -r[1]))
        ranked.remove(best)
        selected.append({**best[2], 'evidence_selection_score': best[0]})
        represented.update(best[3])
    return selected


def select_summary_evidence(candidates, top_k=8, max_chars=18000, require_financial=True):
    """Choose substantive financial passages across pages, with bounded context."""
    metrics = ('revenue', 'operating income', 'net income', 'earnings per share',
               'cash flow', 'gross margin', 'azure', 'capital expenditure',
               'operating expenses', 'bookings', 'remaining performance obligation')
    ranked = []
    for chunk in candidates:
        text = chunk.get('content') or ''
        # Empty picture records and orphan visual fixtures are not summary evidence.
        if not text.strip() or (chunk.get('chunk_type') == 'visual_evidence' and chunk.get('page_start') is None):
            continue
        lower = text.lower()
        score = sum(m in lower for m in metrics)
        if require_financial and (not score or not re.search(r'\d', text)):
            continue
        score += 2 * bool(re.search(r'financial summary|summary of results|commercial highlights', lower))
        score += 0.5 * (chunk.get('chunk_type') == 'table')
        ranked.append((score, chunk))
    selected, signatures, pages = [], set(), set()
    size = 0
    while ranked and len(selected) < top_k:
        represented_documents = {c.get('document_id') for c in selected}
        best = max(ranked, key=lambda r: (r[1].get('document_id') not in represented_documents,
                                         r[0] + (2 if (r[1].get('document_id'), r[1].get('page_start')) not in pages else 0),
                                         -(r[1].get('page_start') or 999)))
        ranked.remove(best)
        score, chunk = best
        signature = ' '.join(chunk['content'].split()).lower()
        if signature in signatures or size + len(chunk['content']) > max_chars:
            continue
        selected.append({**chunk, 'evidence_selection_score': score})
        signatures.add(signature)
        pages.add((chunk.get('document_id'), chunk.get('page_start')))
        size += len(chunk['content'])
    return selected


def ensure_comparison_coverage(db, workspace_id, company_id, selected, question, analysis):
    """Supplement financial comparisons with source passages per quarter/measure.

    Use complete stored chunks, never fabricated figures or benchmark answers.
    This final safeguard runs after MMR so diversity cannot discard required facts.
    """
    periods = analysis.get('fiscal_periods') or []
    if not periods:
        return selected
    if (len(periods) > 1 and analysis.get('requires_multi_document') and not analysis.get('target_metrics')
            and not re.search(r'\brevenue\b|\bcloud\b|\bnet income\b|\boperating margin\b', question, re.I)):
        # Generic filing comparisons need absolute statement values for each
        # quarter. Diversity ranking alone may retain only a growth-rate table.
        try:
            pool = filter_document_scope(db.get_all_chunks(workspace_id, company_id), analysis)
        except Exception:
            logging.getLogger(__name__).warning('Statement coverage unavailable', exc_info=True)
            return selected
        protected, seen = [], set()
        for period in periods:
            matches = []
            for candidate in pool:
                text = candidate.get('content') or ''
                identity = str(candidate.get('document_id') or '') + ' ' + str(candidate.get('source_file') or '')
                if not contains_period(identity, period):
                    continue
                metrics_present = sum(bool(re.search(pattern, text, re.I)) for pattern in (
                    r'\b(?:total\s+)?revenue\b', r'\boperating\s+income\b', r'\bnet\s+income\b'))
                if metrics_present < 2 or not re.search(r'\d', text):
                    continue
                score = (bool(re.search(r'three\s+months\s+ended', text, re.I)),
                         candidate.get('chunk_type') == 'table' or '|' in text,
                         metrics_present, len(re.findall(r'\|', text)))
                matches.append((score, candidate))
            if matches:
                best = max(matches, key=lambda item: item[0])[1]
                protected.append({**best, 'retrieval_source': 'comparison_statement_coverage'})
                seen.add(best['chunk_id'])
        for candidate in selected:
            if candidate['chunk_id'] not in seen:
                protected.append(candidate)
                seen.add(candidate['chunk_id'])
        return protected[:8]
    patterns = []
    lower = question.lower()
    if 'revenue' in lower and 'cloud revenue' not in lower:
        patterns.append(r'(?im)^\s*(?:[-*•]\s*)?(?:total\s+)?revenue\s+(?:was|of|increased|grew)|\|\s*(?:total\s+)?revenue\s*\|')
    if 'cloud' in lower:
        patterns.append(r'(?i)\bmicrosoft cloud revenue\b')
        patterns.append(r'(?i)\bazure and other cloud services revenue\b')
    if 'net income' in lower:
        patterns.append(r'(?i)\bnet income\s+(?:(?:on\s+a\s+)?(?:non-)?GAAP\s+basis\s+)?(?:was|of)|\|\s*net income\s*\|')
    if 'operating margin' in lower:
        patterns.append(r'(?i)\boperating income\s+(?:was|of)|\|\s*operating income\s*\|')
        patterns.append(r'(?im)^\s*(?:total\s+)?revenue\s+(?:was|of)|\|\s*(?:total\s+)?revenue\s*\|')
    if not patterns:
        return selected
    try:
        pool = db.get_all_chunks(workspace_id, company_id)
    except Exception:
        logging.getLogger(__name__).warning('Comparison evidence supplement unavailable', exc_info=True)
        return selected
    protected = []
    seen = set()
    missing_measure = False
    for pattern in patterns:
        for period in periods:
            matches = [c for c in pool if contains_period(c.get('document_id', ''), period)
                       and re.search(pattern, c.get('content') or '')]
            if not matches:
                missing_measure = True
                continue
            # Press-release narrative carries an unambiguous filing period and
            # frequently puts the reported value and its growth in one passage.
            matches.sort(key=lambda c: ('earnings' not in c.get('document_id', ''),
                                        '|' in (c.get('content') or ''),
                                        not bool(re.search(r'(?i)quarter ended|three months|quarter results|(?:first|second|third|fourth) quarter', c.get('content') or '')),
                                        not bool(re.search(r'(?im)^\s*revenue was\b', c.get('content') or '')),
                                        -len(re.findall(pattern, c.get('content') or '')),
                                        c.get('page_start') or 0, c['chunk_id']))
            best = matches[0]
            if best['chunk_id'] not in seen:
                protected.append({**best, 'retrieval_source': 'comparison_coverage'})
                seen.add(best['chunk_id'])
    if protected and not missing_measure and len(periods)>1:
        return protected[:8]
    # Allow up to eight passages for a multi-quarter comparison. Existing context
    # still fills spare slots, but cannot evict the required primary passages.
    for chunk in selected:
        if chunk['chunk_id'] not in seen:
            protected.append(chunk)
            seen.add(chunk['chunk_id'])
    return protected[:8]
