"""Conservative source-bound graph enrichment; no LLM or company-memory writes.

Only direct quarterly prose statements are accepted. This is not a general
financial table parser or an independent semantic correctness assessment.
"""
import hashlib
import json
import re
import unicodedata
from orchestration.financial_facts import facts, metrics
from orchestration.fiscal_periods import extract_fiscal_periods

POLICY = 'source_quarterly_prose_v1'


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()


def attach_period_context(records):
    """Use positioned fiscal headings, retaining full-year scope across pages.

    Missing layout is left unverified. This bounded layout rule is intended for
    simple report prose, not arbitrary multi-column financial tables.
    """
    positioned, unpositioned = [], []
    for record in records:
        box = record.get('source_bbox') or {}
        try:
            top, bottom = float(box['t']), float(box['b'])
            # Docling BOTTOMLEFT has t>b; TOPLEFT has t<b.
            order = -top if top >= bottom else top
            positioned.append((record['document_id'], int(record['page']), order, record['evidence_id'], record))
        except (KeyError, TypeError, ValueError):
            unpositioned.append({**record, 'context_period': None})
    doc, context, heading = None, None, None
    output = []
    for document, page, order, eid, record in sorted(positioned, key=lambda row: row[:4]):
        if document != doc:
            doc, context, heading = document, None, None
        text = record.get('content') or ''
        if record.get('element_type') == 'heading':
            explicit = extract_fiscal_periods(text)
            if re.search(r'\b(fiscal year|full[ -]year|annual)\b', text, re.I) and not re.search(r'\bquarter\b',text,re.I):
                context, heading = 'annual', record
            elif len(explicit) == 1 and re.fullmatch(r'FY\d{2}Q[1-4]',next(iter(explicit))):
                context, heading = next(iter(explicit)), record
            else:
                quarter = re.search(r'\b(first|second|third|fourth) quarter results\b', text, re.I)
                periods = extract_fiscal_periods(document)
                if quarter and len(periods) == 1:
                    q = str(('first','second','third','fourth').index(quarter[1].lower())+1)
                    period = next(iter(periods))
                    if period.endswith('Q'+q):
                        context, heading = period, record
        output.append({**record, 'context_period': context,
                       'period_source_evidence_id': heading['evidence_id'] if heading else None,
                       'period_source_quote': heading['content'] if heading else None})
    return output + unpositioned


def extract_source_fact(record):
    required = ('workspace_id', 'company_id', 'document_id', 'evidence_id', 'content')
    if any(not isinstance(record.get(k), str) or not record[k].strip() for k in required):
        return [], 'missing_source_identity'
    text = record['content'].strip()
    if '|' in text or str(record.get('element_type', '')).lower() in ('table', 'picture', 'image'):
        return [], 'table_or_image_requires_structural_verification'
    periods = extract_fiscal_periods(record['document_id'])
    if len(periods) != 1 or not re.fullmatch(r'FY\d{2}Q[1-4]', next(iter(periods))):
        return [], 'no_unique_document_quarter'
    period = next(iter(periods))
    if record.get('context_period') != period or not record.get('period_source_evidence_id'):
        return [], 'unverified_or_nonquarterly_section_scope'
    if '\ufffd' in text:
        return [], 'damaged_ocr_text'
    local_periods = extract_fiscal_periods(text)
    if local_periods and local_periods != {period}:
        return [], 'conflicting_or_multiple_periods'
    folded = ''.join(c for c in unicodedata.normalize('NFKD', text) if not unicodedata.combining(c))
    if re.search(r'\b(non[ -]?GAAP|adjusted|outlook|expect\w*|forecast\w*|guidance|'
                 r'full[ -]year|fiscal year|year[ -]to[ -]date|annual|twelve months|'
                 r'prior[ -]year|previous|last year|six months|nine months)\b', folded, re.I):
        return [], 'ambiguous_basis_horizon_or_comparison'
    # The row itself must start with a recognized financial metric. Otherwise
    # "segment X revenue" must not be mislabelled as company total revenue.
    clean = re.sub(r'\*\*|__', '', text).strip().lstrip('•-* ').strip()
    prefix = re.match(r'^(?P<metric>Microsoft Cloud revenue|cloud revenue|total revenue|'
                      r'revenue|operating income|net income|gross profit|free cash flow|'
                      r'operating cash flow|capital expenditures|operating expenses|'
                      r'earnings per share|diluted earnings per share|diluted EPS|EPS)'
                      r'(?=\b)', clean, re.I)
    if not prefix:
        return [], 'not_a_direct_metric_statement'
    prefix_metrics = metrics(prefix['metric'])
    parsed = facts(clean, period)
    bound_amounts = {(f['metric'], f['quantity']['value'], f['quantity']['currency'], f['quantity']['unit'])
                     for f in parsed if f['metric'] in prefix_metrics
                     and f['quantity']['currency'] and f['quantity']['unit'] in ('amount','per_share')}
    if len(bound_amounts) != 1:
        return [], 'multiple_or_missing_metric_amounts'
    accepted = []
    for fact in parsed:
        quantity = fact['quantity']
        if fact['metric'] not in prefix_metrics or fact['period'] != period:
            continue
        expected_unit = 'per_share' if fact['metric'] == 'earnings per share' else 'amount'
        if quantity['unit'] != expected_unit or not quantity['currency']:
            continue
        # Only the leading metric can bind the value. Another metric, a new
        # clause, or a growth/comparison predicate before it invalidates that
        # interpretation rather than borrowing its amount.
        start = clean.find(quantity['raw'], prefix.end())
        if start < 0:
            continue
        between = clean[prefix.end():start]
        if not re.fullmatch(r'\s*(?:,?\s*on a GAAP basis,?\s*)?(?:was|were|is|of|:)\s*', between, re.I):
            continue
        if (len(between) > 65 or re.search(r'[;\n]|\b(and|from|to|growth|grew|'
                r'increased|decreased|up|down|versus|compared)\b', between, re.I)):
            continue
        accepted.append(fact)
    unique = {(f['metric'], f['period'], f['quantity']['value'], f['quantity']['unit'],
               f['quantity']['currency']): f for f in accepted}
    if len(unique) != 1:
        return [], 'no_single_unambiguous_explicit_amount'
    fact = next(iter(unique.values()))
    quantity = fact['quantity']
    row = {k: record[k] for k in required if k != 'content'}
    row.update(metric=fact['metric'], period=period, value=quantity['value'],
               unit=quantity['unit'], currency=quantity['currency'], quote=text,
               source_content_sha256=hashlib.sha256(text.encode()).hexdigest(),
               policy=POLICY, period_basis='document_identity',
               review_status='programmatic_source_bound_not_human_reviewed')
    row.update(period_basis='document_identity_and_positioned_heading',
               period_source_evidence_id=record['period_source_evidence_id'],
               period_source_quote=record['period_source_quote'])
    row['id'] = 'source_fact_' + digest(row)
    return [row], None


WRITE_QUERY = '''
UNWIND $batch AS row
MATCH (c:Company {workspace_id: row.workspace_id, company_id: row.company_id})
MATCH (e:Evidence {workspace_id: row.workspace_id, company_id: row.company_id,
                   evidence_id: row.evidence_id})-[:FROM_DOCUMENT]->
      (d:Document {workspace_id: row.workspace_id, company_id: row.company_id,
                   document_id: row.document_id})
MATCH (pe:Evidence {workspace_id: row.workspace_id, company_id: row.company_id,
                    evidence_id: row.period_source_evidence_id})-[:FROM_DOCUMENT]->(d)
MERGE (f:FinancialFact:SourceFinancialFact {id: row.id})
ON CREATE SET f += row
MERGE (c)-[:HAS_FACT]->(f)
MERGE (f)-[:SUPPORTED_BY]->(e)
MERGE (f)-[:PERIOD_SUPPORTED_BY]->(pe)
RETURN count(DISTINCT f) AS matched_facts
'''


def backfill(session, rows):
    """One atomic, idempotent append; abort if any expected source link is absent."""
    if len({r['id'] for r in rows}) != len(rows):
        raise ValueError('Duplicate source fact identities')
    def write(tx):
        result = tx.run(WRITE_QUERY, batch=rows).single()
        count = result['matched_facts'] if result else 0
        if count != len(rows):
            raise RuntimeError('Source graph link missing or outside scope; transaction rolled back')
        return count
    return session.execute_write(write)
