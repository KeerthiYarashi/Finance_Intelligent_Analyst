"""Bind calculation operands to unambiguous financial source facts.

Supports explicit prose and markdown tables with explicit fiscal-period
columns. Unknown year columns and conflicting values fail closed.
"""
import copy
from decimal import Decimal, localcontext
import re
from orchestration.financial_facts import facts, metrics, quantities, source_hash
from orchestration.fiscal_periods import extract_fiscal_periods


def bound_facts(source):
    text = source.get('content') or ''
    metadata = source.get('metadata') or {}
    periods = extract_fiscal_periods(source.get('document_id') or '')
    periods.update(extract_fiscal_periods(str(metadata.get('period') or '')))
    if re.search(r'<table\b', text, re.I):
        from verification.operand_binding import bind_free_cash_flow
        result = []
        for period in periods:
            if not re.fullmatch(r'FY\d{2}', period):
                continue
            try:
                receipt = bind_free_cash_flow(text, '20'+period[2:],
                    metadata.get('source_url', ''), metadata.get('currency'))
            except ValueError:
                continue
            if receipt['status'] != 'VERIFIED':
                continue
            for label, key in [('operating cash flow','cash_from_operations'),
                               ('capital expenditures','capex_magnitude')]:
                quantity = quantities('$'+receipt['exact_operands'][key]+' million')[0]
                result.append(dict(metric=label, period=period, quantity=quantity))
        return result
    # Do not assign annual prose in a quarter filing to that quarter.
    default = next(iter(periods)) if len(periods) == 1 and not re.search(
        r'fiscal year ended|full.year|annual results', text, re.I) else None
    result = facts(text, default)
    header = {}; scale = ''; currency = ''
    for line in text.splitlines():
        if '|' not in line:
            header = {}
            scale = ''; currency = ''
            continue
        cells = [c.strip() for c in line.strip().strip('|').split('|')]
        unit = re.search(r'(\$|USD|EUR|GBP)\s+in\s+(millions?|billions?|thousands?)', line, re.I)
        if unit:
            currency = 'USD' if unit[1] == '$' else unit[1].upper()
            scale = unit[2].lower().rstrip('s')
        column_periods = {i: next(iter(p)) for i,c in enumerate(cells)
                          if len(p := extract_fiscal_periods(c)) == 1}
        if column_periods:
            header = column_periods
            continue
        labels = metrics(cells[0]) if cells else []
        if len(labels) != 1 or not header:
            continue
        for col, period in header.items():
            if col >= len(cells):
                continue
            values = quantities(cells[col], default_scale=scale, default_currency=currency)
            if len(values) == 1:
                result.append(dict(metric=labels[0], period=period, quantity=values[0]))
    return result


def calculate_with_sources(calculator, plan, sources, question):
    """Repair uniquely bound operands, then calculate using Decimal arithmetic."""
    def fail(reason):
        return dict(status='INSUFFICIENT_INPUTS', reason=reason,
                    source_binding={'status':'FAIL', 'reason':reason})
    operation = plan.get('operation')
    roles = {'absolute_difference':('old','new'), 'percentage_change':('old','new'),
             'percentage_growth':('old','new'), 'ratio':('numerator','denominator'),
             'margin':('part','total'), 'percentage_of_total':('part','total')}
    raw = plan.get('inputs')
    if not isinstance(raw, dict) or not raw:
        return fail('MISSING_PLAN_INPUTS')
    keys = roles.get(operation, tuple(raw) if operation in ('sum','average') else ())
    if not keys or set(keys) != set(raw):
        return fail('UNSUPPORTED_OR_MALFORMED_OPERATION')
    requested = sorted(extract_fiscal_periods(question))
    if len(requested)==2 and re.search(r'\bfrom\b.+\bto\b',question,re.I):
        tokens=re.findall(r'FY[\s_-]*(?:\d{4}|\d{2})(?:[\s_-]*Q[1-4])?|Q[1-4][\s_-]*FY[\s_-]*(?:\d{4}|\d{2})',question,re.I)
        ordered=list(dict.fromkeys(p for token in tokens for p in extract_fiscal_periods(token)))
        if len(ordered)==2:requested=ordered
    requested_metrics = metrics(question)
    bank = [(s,f) for s in sources for f in bound_facts(s)]
    repaired = copy.deepcopy(plan); values={}; receipts=[]; currencies=set()
    for key in keys:
        arg = raw[key]
        if not isinstance(arg, dict) or not arg.get('evidence_id'):
            return fail('INPUT_MISSING_EVIDENCE')
        metric = arg.get('metric')
        if metric:
            parsed=metrics(str(metric).replace('_',' '))
            if len(parsed)!=1:return fail('UNKNOWN_OPERAND_METRIC')
            metric=parsed[0]
        if operation == 'absolute_difference' and 'free cash flow' in question.lower():
            expected_metric = 'capital expenditures' if key == 'old' else 'operating cash flow'
            if metric and metric != expected_metric:
                return fail('WRONG_OPERAND_METRIC')
            metric = expected_metric
        elif operation == 'margin' and 'operating margin' in question.lower():
            expected_metric = 'operating income' if key == 'part' else 'revenue'
            if metric and metric != expected_metric:
                return fail('WRONG_OPERAND_METRIC')
            metric = expected_metric
        elif not metric and len(requested_metrics) == 1:
            metric = requested_metrics[0]
        elif len(requested_metrics)==1 and metric!=requested_metrics[0]:
            return fail('WRONG_OPERAND_METRIC')
        if not metric:
            return fail('AMBIGUOUS_OPERAND_METRIC')
        period = arg.get('period')
        canonical = extract_fiscal_periods(str(period or ''))
        if period and len(canonical) != 1:
            return fail('AMBIGUOUS_OPERAND_PERIOD')
        period = next(iter(canonical)) if canonical else None
        if not period and len(requested) == 1:
            period = requested[0]
        if not period and len(requested) == 2 and key in ('old','new'):
            period = requested[0 if key == 'old' else 1]
        if len(requested)==2 and key in ('old','new') and period!=requested[0 if key=='old' else 1]:
            return fail('REVERSED_OPERAND_PERIOD')
        if not period or (requested and period not in requested):
            return fail('OPERAND_PERIOD_NOT_REQUESTED')
        candidates = [(s,f) for s,f in bank if arg['evidence_id'] in s.get('evidence_ids', [])
                      and f['metric'] == metric and f['period'] == period
                      and f['quantity']['unit'] == 'amount']
        signatures = {(Decimal(f['quantity']['value']),f['quantity']['currency']) for s,f in candidates}
        if len(signatures) != 1:
            return fail('MISSING_OR_CONFLICTING_SOURCE_OPERAND')
        source, fact = candidates[0]; quantity=fact['quantity']
        if not quantity['currency']:
            return fail('UNVERIFIED_CURRENCY')
        currencies.add(quantity['currency']); values[key]=Decimal(quantity['value'])
        repaired['inputs'][key]['value_str'] = quantity['raw']
        receipts.append(dict(argument=key, metric=metric, period=period,
            evidence_id=arg['evidence_id'], chunk_id=source.get('chunk_id'),
            document_id=source.get('document_id'), source_sha256=source_hash(source),
            original_value=arg.get('value_str'), bound_value=quantity['raw'],
            normalized_value=quantity['value']))
    if len(currencies) != 1:
        return fail('CURRENCY_MISMATCH')
    with localcontext() as ctx:
        ctx.prec=40
        if operation in ('percentage_change','percentage_growth'):
            if not values['old']:return fail('ZERO_DENOMINATOR')
            result=(values['new']-values['old'])/abs(values['old'])*100;unit='percent'
        elif operation=='absolute_difference':result=values['new']-values['old'];unit='absolute'
        elif operation in ('ratio','margin','percentage_of_total'):
            part,total=('numerator','denominator') if operation=='ratio' else ('part','total')
            if not values[total]:return fail('ZERO_DENOMINATOR')
            result=values[part]/values[total]*(1 if operation=='ratio' else 100)
            unit='ratio' if operation=='ratio' else 'percent'
        elif operation=='sum':result=sum(values.values());unit='absolute'
        else:result=sum(values.values())/len(values);unit='absolute'
    # Keep the existing result contract while carrying an exact verification receipt.
    return dict(status='SUCCESS',operation=operation,result=float(result),exact_result=str(result),
        normalized_inputs={k:float(v) for k,v in values.items()},evidence_ids=[r['evidence_id'] for r in receipts],
        unit=unit,currency=next(iter(currencies)),formula=operation,
        source_binding={'status':'PASS','operands':receipts,'policy':'source_bound_decimal_v1'})


def computed_answer_matches(calculation, answer):
    """Compare normalized answer quantities with a display-precision allowance.

    Unlike the legacy 2% tolerance, a whole-number million claim is allowed
    only half a million rounding error, so 3239 cannot match 3215.4.
    """
    desired=Decimal(calculation['exact_result'])
    unit=calculation.get('unit')
    if unit=='ratio':
        match=re.search(r'\bratio\s*(?:(?:was|is|of)\s*)?[:=]?\s*\*{0,2}([-+]?\d+(?:\.\d+)?)',answer,re.I)
        if not match:return False
        decimals=len(match[1].split('.')[1]) if '.' in match[1] else 0
        return abs(Decimal(match[1])-desired)<=Decimal(10)**(-decimals)/2
    for q in quantities(answer):
        if unit=='percent':
            if q['unit']!='percent':continue
        elif unit=='absolute':
            if q['unit']!='amount' or q['currency']!=calculation.get('currency'):continue
        else:return False
        raw=q['raw'].replace(',','')
        match=re.search(r'[-+]?\d+(?:\.\d+)?',raw)
        if not match:continue
        decimals=len(match[0].split('.')[1]) if '.' in match[0] else 0
        scale=next((factor for token,factor in [('trillion',12),('billion',9),('million',6),('thousand',3)]
                    if re.search(r'\b'+token+r'\b',raw,re.I)),0)
        short=re.search(r'\d\s*([TBMK])\b',raw,re.I)
        if short:scale={'T':12,'B':9,'M':6,'K':3}[short[1].upper()]
        tolerance=Decimal(10)**(scale-decimals)/2
        if abs(Decimal(q['value'])-desired)<=tolerance:return True
    return False
