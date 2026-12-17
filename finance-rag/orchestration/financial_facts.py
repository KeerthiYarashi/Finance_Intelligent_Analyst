"""Conservative financial claim parsing, shared by validation and memory admission.

Explicit prose only: ambiguous multi-period sentences and table columns are not
converted into trusted memory facts. This is a bounded parser, not a general
financial statement understanding model.
"""
import hashlib
import re
from decimal import Decimal, InvalidOperation

from orchestration.fiscal_periods import extract_fiscal_periods

FACT_POLICY_VERSION = 'explicit_financial_facts_v1'
_METRIC = re.compile(
    r'\b(microsoft cloud revenue|cloud revenue|azure(?: and other cloud services)? revenue|'
    r'net income|operating income|operating profit|gross profit|free cash flow|'
    r'operating cash flow|cash flow from operations|capital expenditures?|'
    r'operating expenses?|earnings per share|diluted eps|eps|gross margin|'
    r'operating margin|(?:total\s+)?revenue)\b', re.I)
_ALIASES = {'total revenue': 'revenue', 'microsoft cloud revenue': 'cloud revenue',
            'operating profit': 'operating income',
            'cash flow from operations': 'operating cash flow', 'diluted eps': 'earnings per share',
            'eps': 'earnings per share', 'capital expenditure': 'capital expenditures',
            'operating expense': 'operating expenses'}
_QUANTITY = re.compile(
    r'(?<![\w.])(?P<currency>USD|EUR|GBP|JPY|CNY|INR|\$|€|£|¥|₹)?\s*'
    r'(?P<number>[-+−]?\d+(?:,\d{3})*(?:\.\d+)?)(?P<closing_paren>\))?\s*'
    r'(?P<scale>trillion|billion|million|thousand|[TBMK](?![a-z]))?\s*'
    r'(?P<suffix>percentage points?|percent(?:age)?|%|basis points?|bps|per share|/share)?', re.I)
_CURRENCIES = {'$': 'USD', '€': 'EUR', '£': 'GBP', '₹': 'INR', '¥': 'JPY'}
_SCALES = {'trillion': 12, 't': 12, 'billion': 9, 'b': 9,
           'million': 6, 'm': 6, 'thousand': 3, 'k': 3}


def metrics(text):
    return sorted({_ALIASES.get(m[0].lower(), m[0].lower()) for m in _METRIC.finditer(text)})


def quantities(text, default_scale='', default_currency='', per_share=False):
    """Extract explicit money, scaled quantities, percentages and per-share values.

    Plain numbers, fiscal labels, dates and source numbers are deliberately not
    treated as claims. Normalization never assumes an unreported factor of 1000.
    """
    text = re.sub(r'\*\*|__', '', text)
    result = []
    for match in _QUANTITY.finditer(text):
        currency, scale, suffix = match['currency'], match['scale'], (match['suffix'] or '').lower()
        if not (currency or scale or suffix or default_scale):
            continue
        try:
            value = Decimal(match['number'].replace(',', '').replace('−', '-'))
        except InvalidOperation:
            continue
        if (text[:match.start()].rstrip().endswith('(')
                and (match['closing_paren'] or text[match.end():].lstrip().startswith(')'))):
            value = -abs(value)
        currency = currency or default_currency
        currency = _CURRENCIES.get(currency, currency.upper() if currency else '')
        inline = re.match(r'\s*\(\s*in\s+(thousands?|millions?|billions?|trillions?)\s*\)', text[match.end():], re.I)
        inherited_scale = inline[1].lower().rstrip('s') if inline else default_scale
        if suffix in ('%', 'percent', 'percentage'):
            unit = 'percent'
        elif suffix.startswith('percentage point'):
            unit = 'percentage_points'
        elif suffix in ('bps', 'basis point', 'basis points'):
            unit = 'percentage_points'
            value /= 100
        elif suffix in ('per share', '/share') or per_share:
            unit = 'per_share'
        else:
            unit = 'amount'
        if unit in ('percent', 'percentage_points'):
            currency = ''
            if re.search(r'\b(?:decrease(?:d)?|decline(?:d)?|fell|down|reduced)(?:\s+(?:by|of))?\s*$',text[:match.start()],re.I):
                value=-abs(value)
        effective_scale = scale or (inherited_scale if unit == 'amount' else '')
        value *= Decimal(10) ** _SCALES.get((effective_scale or '').lower(), 0)
        result.append({'value': str(value), 'currency': currency, 'unit': unit,
                       'raw': match[0].strip(), 'start': match.start(), 'end': match.end()})
    return result


def table_quantities(source):
    """Read explicit shared scale headers without guessing fiscal-year columns.

    Returns metric/quantity pairs, not period-verified facts. Consequently this
    cannot admit a table value into persistent memory by itself.

    Tables are recognised in two ways:
    1. A row matching ``$ in millions`` (or similar) sets header + scale.
    2. Otherwise, the first non-separator ``|``-containing row is treated as
       column headers (with empty scale/currency).  This enables tables such
       as dividend schedules that have ``Dividend Per Share`` columns.

    Inline scale annotations like ``(In millions)`` in data cells are also
    detected and applied to the quantities in that cell.
    """
    text = source.get('content') or ''
    result = []
    meta = source.get('metadata') or {}
    source_periods = extract_fiscal_periods(str(source.get('document_id') or ''))
    if isinstance(meta, dict):
        source_periods |= extract_fiscal_periods(str(meta.get('period') or ''))
    default_period = next(iter(source_periods)) if len(source_periods) == 1 else None

    header, scale, currency = None, '', ''
    header_candidate_set = False  # True once we've assigned a header row
    for line in text.splitlines():
        if '|' not in line:
            header, scale, currency = None, '', ''
            header_candidate_set = False
            continue
        cells = [c.strip() for c in line.strip().strip('|').split('|')]
        if re.fullmatch(r'[\s|:\-]+', line):
            continue
        # Detect explicit scale headers like "$ in millions"
        unit_header = re.search(r'(\$|USD|EUR|GBP|INR|€|£|₹)\s+in\s+(thousands?|millions?|billions?|trillions?)', line, re.I)
        if unit_header:
            currency, scale = unit_header[1], unit_header[2].lower().rstrip('s')
            header = cells
            header_candidate_set = True
            continue
        # Detect inline scale annotation in data cells, e.g. "(In millions)"
        inline_scale_match = re.search(r'\((?i:in\s+(thousands?|millions?|billions?|trillions?))\)', line)
        if inline_scale_match and not header_candidate_set:
            # This row is a sub-header / scale-annotation row; set scale and skip
            scale = inline_scale_match[1].lower().rstrip('s')
            if header is None:
                header = cells
                header_candidate_set = True
            continue
        # If we haven't seen any header yet, treat this row as the header
        if not header_candidate_set:
            header = cells
            header_candidate_set = True
            continue
        if header is None or len(cells) != len(header):
            continue
        row_metrics = metrics(cells[0])
        row_scale_match = re.search(r'\((?i:in\s+(thousands?|millions?|billions?|trillions?))\)', cells[0])
        row_scale = row_scale_match[1].lower().rstrip('s') if row_scale_match else scale
        for index, cell in enumerate(cells[1:], 1):
            column_metrics = metrics(header[index])
            metric = column_metrics[0] if len(column_metrics) == 1 else row_metrics[0] if len(row_metrics) == 1 else None
            share = bool(re.search(r'per.share|\beps\b', header[index], re.I))
            col_periods = extract_fiscal_periods(header[index])
            row_periods = extract_fiscal_periods(cells[0])
            cell_period = (next(iter(col_periods)) if len(col_periods) == 1 else
                           next(iter(row_periods)) if len(row_periods) == 1 else None)
            # Detect per-cell inline scale, e.g. "(In millions)" in a cell
            cell_scale_match = re.search(r'\((?i:in\s+(thousands?|millions?|billions?|trillions?))\)', cell)
            cell_scale = cell_scale_match[1].lower().rstrip('s') if cell_scale_match else row_scale
            for quantity in quantities(cell, default_scale=cell_scale, default_currency=currency, per_share=share):
                result.append({'metric': metric, 'quantity': quantity, 'period': cell_period})
    return result


def consistent_with_reported_rounding(exact, rounded):
    """Validator-only consistency check when an exact table cell also supports it."""
    if exact['currency'] != rounded['currency'] or exact['unit'] != rounded['unit']:
        return False
    match = _QUANTITY.search(rounded['raw'])
    if not match or '.' not in match['number']:
        return False
    decimals = len(match['number'].split('.')[1])
    step = Decimal(10) ** (_SCALES.get((match['scale'] or '').lower(), 0) - decimals)
    return abs(Decimal(exact['value']) - Decimal(rounded['value'])) <= step / 2


def same_quantity(left, right):
    """Compare normalized quantities without discarding financial direction."""
    if left['unit'] != right['unit'] or left['currency'] != right['currency']:
        return False
    a, b = Decimal(left['value']), Decimal(right['value'])
    tol = max(Decimal('0.000001'), abs(b) * Decimal('0.000001'))
    return abs(a - b) <= tol


def facts(text, default_period=None):
    """Bind each explicit amount to its preceding metric and one local period.

    A single-period heading can supply the period for following prose. Markdown
    tables and sentences with several periods remain unverified, never guessed.
    """
    found = []
    period = default_period
    clean = re.sub(r'\*\*|__', '', str(text or ''))
    for segment in re.split(r'\n|;|(?<=[.!?])\s+(?=[A-Z])', clean):
        if '|' in segment:
            continue
        local = extract_fiscal_periods(segment)
        if len(local) > 1:
            continue
        if len(local) == 1:
            period = next(iter(local))
        if not period:
            continue
        labels = list(_METRIC.finditer(segment))
        for amount in quantities(segment):
            preceding = [m for m in labels if m.end() <= amount['start']]
            if not preceding:
                continue
            label = preceding[-1]
            between = segment[label.end():amount['start']]
            # Growth and comparisons need an explicit measurement basis rather
            # than conflating a reported level with a derived percentage.
            if re.search(r'\b(growth|grew|increased|decreased|change|versus|from|up|down)\b', between, re.I):
                continue
            metric = _ALIASES.get(label[0].lower(), label[0].lower())
            if metric == 'earnings per share' and amount['unit'] == 'amount':
                amount = {**amount, 'unit': 'per_share'}
            found.append({'metric': metric, 'period': period, 'quantity': amount})
    return found


def same_fact(left, right):
    return (left['metric'] == right['metric'] and left['period'] == right['period']
            and same_quantity(left['quantity'], right['quantity']))


def source_hash(source):
    """Hash source identity and exact content; used as an admission receipt."""
    import json
    payload = [source.get('document_id'), source.get('chunk_id'),
               sorted(source.get('evidence_ids') or []), source.get('content')]
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False).encode('utf-8')).hexdigest()


def source_facts(source):
    periods = extract_fiscal_periods(str(source.get('document_id') or ''))
    meta = source.get('metadata') or {}
    if isinstance(meta, dict):
        periods |= extract_fiscal_periods(str(meta.get('period') or ''))
    default = next(iter(periods)) if len(periods) == 1 else None
    return facts(source.get('content') or '', default)
