"""Exact, source-bound FCF calculation for explicitly labeled HTML tables.

This experimental adapter is intentionally narrow. The revised calculation
workflow uses it for supported HTML sources; the frozen benchmark is unchanged.
"""
from decimal import Decimal, InvalidOperation
import hashlib
import re
from bs4 import BeautifulSoup


def _decimal(cell):
    value = cell.replace(',', '').replace('$', '').strip()
    if value.startswith('(') and value.endswith(')'):
        value = '-' + value[1:-1]
    if not re.fullmatch(r'-?\d+(?:\.\d+)?', value):
        raise ValueError('Cell is not an explicit financial amount')
    return Decimal(value)


def bind_free_cash_flow(html, fiscal_year, source_url, currency):
    """Select unique year/metric cells and compute FCF without rounding inputs.

Currency is required source metadata, not guessed from a dollar symbol.
Supported table units are explicitly stated millions. Ambiguous/missing
bindings fail closed. Reported FCF is used for audit only, never as an operand.
"""
    if currency != 'USD' or not re.fullmatch(r'20\d{2}', str(fiscal_year)):
        raise ValueError('Unsupported currency or fiscal year')
    source_hash = hashlib.sha256(html.encode('utf-8')).hexdigest()
    matches = []
    labels = {'cash_from_operations': 'Net cash provided by operating activities',
              'capex_signed_cash_flow': 'Purchases of land, buildings, and equipment',
              'reported_free_cash_flow': 'Free cash flow'}
    for ti, table in enumerate(BeautifulSoup(html, 'html.parser').find_all('table')):
        rows = [[c.get_text(' ', strip=True) for c in tr.find_all(['td', 'th'], recursive=False)]
                for tr in table.find_all('tr')]
        headers = [(ri, row) for ri, row in enumerate(rows)
                   if row and row[0].lower() == 'in millions' and str(fiscal_year) in row]
        for hi, header in headers:
            columns = [i for i, cell in enumerate(header) if cell == str(fiscal_year)]
            if len(columns) != 1:
                continue
            col = columns[0]; cells = {}
            for key, label in labels.items():
                found = [(ri, row) for ri, row in enumerate(rows)
                         if ri > hi and row and row[0] == label and len(row) > col]
                if len(found) != 1:
                    break
                ri, row = found[0]
                try:
                    value = _decimal(row[col])
                except ValueError:
                    break
                cells[key] = dict(value=str(value), cell_text=row[col], row_label=label,
                                  row_index=ri, column_index=col)
            if len(cells) == len(labels):
                matches.append(dict(table_index=ti, cells=cells))
    if len(matches) != 1:
        raise ValueError('Missing or ambiguous year/metric/unit binding')
    match = matches[0]; cells = match['cells']
    operating = Decimal(cells['cash_from_operations']['value'])
    capex = abs(Decimal(cells['capex_signed_cash_flow']['value']))
    result = operating - capex
    agreement = result == Decimal(cells['reported_free_cash_flow']['value'])
    return dict(status='VERIFIED' if agreement else 'SOURCE_CONFLICT', fiscal_year=str(fiscal_year), currency=currency, unit='million',
        source_url=source_url, source_sha256=source_hash, table_index=match['table_index'],
        cells=cells, exact_operands=dict(cash_from_operations=str(operating), capex_magnitude=str(capex)),
        result=str(result), formula='cash_from_operations - abs(capex_cash_flow)',
        agrees_with_reported_fcf=agreement)


def verify_proposal(receipt, inputs, result, currency='USD', unit='million'):
    """Check exact proposed operands, separately from arithmetic consistency."""
    issues=[]
    if receipt.get('status') != 'VERIFIED':
        issues.append('SOURCE_NOT_VERIFIED')
    if currency != receipt['currency'] or unit != receipt['unit']:
        issues.append('CURRENCY_OR_UNIT_MISMATCH')
    for key, expected in receipt['exact_operands'].items():
        try:
            actual = Decimal(str(inputs[key]))
            valid = actual.is_finite() and actual == Decimal(expected)
        except (KeyError, InvalidOperation, ValueError):
            valid = False
        if not valid:
            issues.append('SOURCE_OPERAND_MISMATCH:'+key)
    try:
        actual_result = Decimal(str(result))
        if not actual_result.is_finite() or actual_result != Decimal(receipt['result']):
            issues.append('RESULT_MISMATCH')
    except (InvalidOperation, ValueError):
        issues.append('INVALID_RESULT')
    return dict(accepted=not issues, issues=issues,
                source_bound_result=receipt['result'], repaired_operands=receipt['exact_operands'])
