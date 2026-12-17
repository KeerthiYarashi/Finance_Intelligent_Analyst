"""Bounded income-statement tool: explicit duration columns and unit captions.

Reads complete original chunks. No benchmark answers, inferred money scale,
segment aggregation, or LLM arithmetic. Tool evidence is separate from the
bounded generation context and never passed to the generator by this path.
"""
import re
from decimal import Decimal, localcontext
from orchestration.financial_facts import source_hash, metrics
from orchestration.fiscal_periods import extract_fiscal_periods


def cells(table, caption):
    text = table.get('content') or ''
    unit_text = caption.get('content') or ''
    if table.get('document_id') != caption.get('document_id'):
        return []
    page, unit_page = table.get('page_start'), caption.get('page_start')
    if page is None or unit_page is None or page-unit_page not in (0,1):
        return []
    if page != unit_page and not re.search(r'(?im)^\s*#*\s*INCOME STATEMENTS\s*$', unit_text):
        return []
    unit = re.search(r'\bin\s+(thousands|millions|billions)\b', unit_text, re.I)
    periods = extract_fiscal_periods(table.get('document_id'))
    if not unit or len(periods) != 1 or '$' not in text:
        return []
    doc_period = next(iter(periods))
    match = re.fullmatch(r'FY(\d{2})Q([1-4])', doc_period)
    if not match:
        return []
    fiscal_year, quarter = int(match[1]), int(match[2])
    lines = [[c.strip() for c in line.strip().strip('|').split('|')]
             for line in text.splitlines() if line.strip().startswith('|')]
    duration = next((row for row in lines if any('Three Months Ended' in c for c in row)), None)
    def column_year(cell):
        # Docling can merge a date into one header cell ("June 30, 2024")
        # while the adjacent cell contains only "2025". Both are explicit years.
        match = re.fullmatch(r'(?:(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},?\s+)?(20\d{2})', cell, re.I)
        return int(match[1]) if match else None
    years = next((row for row in lines if sum(column_year(c) is not None for c in row) >= 2), None)
    if not duration or not years or len(duration) != len(years):
        return []
    calendar_years = {column_year(c) for c in years if column_year(c) is not None}
    if len(calendar_years) != 2 or max(calendar_years)-min(calendar_years) != 1:
        return []
    current = max(calendar_years)
    if current % 100 not in (fiscal_year, (fiscal_year-1) % 100):
        return []
    column_periods = {}
    for col in range(1, len(years)):
        year = column_year(years[col])
        if year is None:
            continue
        fy = fiscal_year-(current-year)
        if 'Three Months Ended' in duration[col]:
            column_periods[col] = f'FY{fy:02d}Q{quarter}'
        elif quarter == 4 and 'Twelve Months Ended' in duration[col]:
            column_periods[col] = f'FY{fy:02d}'
    result = []
    for row in lines:
        metric = {'total revenue':'revenue','operating income':'operating income','net income':'net income'}.get(row[0].lower())
        if not metric:
            continue
        for col, period in column_periods.items():
            if col >= len(row) or not re.fullmatch(r'\$?\d[\d,]*(?:\.\d+)?', row[col]):
                continue
            result.append({'metric':metric,'period':period,'value':str(Decimal(row[col].replace('$','').replace(',',''))),
                'scale':unit[1].lower().rstrip('s'),'currency':'USD','raw_cell':row[col]})
    return result


def read_statement(pool, question, analysis):
    overview = bool(analysis.get('requires_multi_document') and not analysis.get('target_metrics')
                    and not re.search(r'\brevenue\b|\bcloud\b|\bnet income\b|\boperating margin\b', question, re.I))
    annual = bool(analysis.get('direct_fact_lookup') and re.search(r'full.year|annual',question,re.I)
                  and re.search(r'\brevenue\b',question,re.I))
    margin = bool(re.search(r'\boperating margin\b',question,re.I))
    comparison = bool(
        re.search(r'\bcompare\b.*\bnet income\b', question, re.I)
        and metrics(question) == ['net income']
        and not re.search(r'percent|%|change|growth|difference|calculate', question, re.I)
    )
    growth = bool(re.search(r'\brevenue\b', question, re.I) and re.search(r'\bgrowth\b', question, re.I)
                  and not re.search(r'\bcagr\b|compound|annualized|per.share|per.employee|organic', question, re.I))
    lookup_metric='net income' if re.search(r'\bnet income\b',question,re.I) else 'revenue'
    lookup=bool(analysis.get('direct_fact_lookup') and not annual and
                re.search(r'\bnet income\b|\btotal revenue\b',question,re.I))
    if lookup:
        residual=re.sub(r"\b[A-Za-z][A-Za-z0-9&.-]*['’]s\b",'',question)
        residual=re.sub(r'FY[\s_-]*(?:\d{4}|\d{2})(?:[\s_-]*Q[1-4])?|Q[1-4][\s_-]*FY[\s_-]*(?:\d{4}|\d{2})','',residual,flags=re.I)
        residual=re.sub(r'\b(?:what|was|were|is|are|the|reported|gaap|total|net|income|revenue|in|for|of|most|recent|latest|current|quarter|period|fiscal|year)\b','',residual,flags=re.I)
        lookup=not bool(re.sub(r'[\s?.,]','',residual))
    if not (annual or margin or comparison or lookup or overview or growth) or re.search(r'non.?gaap|adjusted|segment|constant currency|azure|cloud|windows|linkedin|xbox|productivity|personal computing',question,re.I):
        return None
    periods = sorted(set().union(*(extract_fiscal_periods(p) for p in analysis.get('fiscal_periods',[]))))
    if not periods or len(periods)>4 or (annual and (len(periods)!=1 or 'Q' in periods[0])):
        return None
    if growth:
        if len(periods) != 2 or any('Q' not in p for p in periods) or metrics(question) != ['revenue']:
            return None
        # Preserve an explicit "from A to B" direction, including reverse time.
        direction = re.search(r'\bfrom\b(.+?)\bto\b(.+?)(?:[?.]|$)', question, re.I)
        if direction:
            before, after = (extract_fiscal_periods(part) for part in direction.groups())
            if len(before) != 1 or len(after) != 1 or before == after or before | after != set(periods):
                return None
            periods = [next(iter(before)), next(iter(after))]
    captions = [s for s in pool if re.search(r'\bin\s+(thousands|millions|billions)\b',s.get('content') or '',re.I)]
    bank = []
    for source in pool:
        if '| Total revenue' not in (source.get('content') or ''):
            continue
        for caption in captions:
            for fact in cells(source,caption):
                if fact['period'] in periods:
                    bank.append((fact,source,caption))
    required = ['revenue','operating income','net income'] if overview else [lookup_metric] if lookup else ['net income'] if comparison else ['revenue','operating income'] if margin else ['revenue']
    selected, rows = [], []
    for period in periods:
        values = {}
        for metric in required:
            candidates = [(f,s,c) for f,s,c in bank if f['metric']==metric and f['period']==period]
            # Cite each quarter's own filing when available, rather than
            # relying only on its comparative column in a later filing.
            native = [
                (f, s, c) for f, s, c in candidates
                if period in extract_fiscal_periods(f"{s.get('document_id') or ''} {s.get('source_file') or ''}")
            ]
            if native:
                candidates = native
            if len({(f['value'],f['scale'],f['currency']) for f,s,c in candidates}) != 1:
                return None
            fact, table, caption = candidates[0]
            if not table.get('evidence_ids') or not caption.get('evidence_ids'):
                return None
            values[metric] = fact
            for source in (table,caption):
                if not any(s['chunk_id']==source['chunk_id'] for s in selected):
                    selected.append(source)
        if overview:
            rows.append({'period':period,'metrics':values})
        elif lookup:
            rows.append({'period':period,'value':values[lookup_metric]})
        elif comparison:
            rows.append({'period':period,'net_income':values['net income']})
        elif margin:
            numerator, denominator = values['operating income'], values['revenue']
            if numerator['scale'] != denominator['scale'] or Decimal(denominator['value']) <= 0:
                return None
            with localcontext() as ctx:
                ctx.prec=40
                exact = Decimal(numerator['value'])/Decimal(denominator['value'])*100
            rows.append({'period':period,'operating_income':numerator,'revenue':denominator,'exact_percent':str(exact)})
        else:
            rows.append({'period':period,'revenue':values['revenue']})
    def citations(period):
        ids = {s['chunk_id'] for f,s,c in bank if f['period']==period for s in (s,c)}
        return ' '.join(f'[SOURCE {i}]' for i,s in enumerate(selected,1) if s['chunk_id'] in ids)
    if growth:
        old, new = (row['revenue'] for row in rows)
        if old['scale'] != new['scale'] or old['currency'] != new['currency'] or Decimal(old['value']) <= 0:
            return None
        with localcontext() as ctx:
            ctx.prec = 40
            exact = (Decimal(new['value']) - Decimal(old['value'])) / Decimal(old['value']) * 100
        answer = (f"Source values (quarterly total revenue):\n"
                  f"- {periods[0]}: ${Decimal(old['value']):,} {old['scale']} {citations(periods[0])}\n"
                  f"- {periods[1]}: ${Decimal(new['value']):,} {new['scale']} {citations(periods[1])}\n\n"
                  f"Formula: (new revenue - old revenue) / old revenue × 100.\n\n"
                  f"Calculation: ({new['value']} - {old['value']}) / {old['value']} × 100 = {exact:.2f}%.\n\n"
                  f"Revenue growth from {periods[0]} to {periods[1]}: **{exact:.2f}%**.")
    elif overview:
        labels = {'revenue':'Total revenue','operating income':'Operating income','net income':'GAAP net income'}
        answer='| Metric | ' + ' | '.join(periods) + ' |\n|---|' + '---:|'*len(periods) + '\n'
        for metric in required:
            answer+='| '+labels[metric]+' | '+' | '.join(
                f"${Decimal(row['metrics'][metric]['value']):,} {row['metrics'][metric]['scale']}" for row in rows)+' |\n'
        answer+='\nSources:\n'
        for row in rows:
            native_ids = {s['chunk_id'] for f,s,c in bank if f['period']==row['period']
                          and row['period'] in extract_fiscal_periods(s.get('document_id')) for s in (s,c)}
            refs = ' '.join(f'[SOURCE {i}]' for i,s in enumerate(selected,1) if s['chunk_id'] in native_ids)
            answer+=f"- {row['period']}: {refs or citations(row['period'])}\n"
        answer+='\nFigures use the three-month statement columns and their explicit source unit captions.'
    elif lookup:
        fact=rows[0]['value']
        answer=f"{periods[0]} {lookup_metric}: ${Decimal(fact['value']):,} {fact['scale']} {citations(periods[0])}."
    elif annual:
        fact=rows[0]['revenue']
        answer=f"Full-year {periods[0]} revenue: ${Decimal(fact['value']):,} {fact['scale']} {citations(periods[0])}."
    elif margin:
        answer='Operating margin = operating income / total revenue × 100.\n\n| Period | Operating margin | Sources |\n|---|---:|---|\n'
        answer+='\n'.join(f"| {r['period']} | {Decimal(r['exact_percent']):.2f}% | {citations(r['period'])} |" for r in rows)
        numbers=[Decimal(r['exact_percent']) for r in rows]
        if len(numbers)>1:
            trend='falling' if all(a>b for a,b in zip(numbers,numbers[1:])) else 'rising' if all(a<b for a,b in zip(numbers,numbers[1:])) else 'mixed'
            answer+=f'\n\nThe quarterly trend is {trend}.'
    else:
        if len({r['net_income']['scale'] for r in rows})!=1:return None
        answer='| Period | GAAP net income | Sources |\n|---|---:|---|\n'
        answer+='\n'.join(f"| {r['period']} | ${Decimal(r['net_income']['value']):,} {r['net_income']['scale']} | {citations(r['period'])} |" for r in rows)
        highest=max(Decimal(r['net_income']['value']) for r in rows)
        winners=', '.join(r['period'] for r in rows if Decimal(r['net_income']['value'])==highest)
        answer+=f'\n\nHighest reported GAAP net income: {winners}.'
    receipt={'policy':'explicit_statement_columns_v1','question':question,'rows':rows,
             'source_hashes':{s['chunk_id']:source_hash(s) for s in selected},
             'tool_evidence_chars':sum(len(s.get('content','')) for s in selected)}
    return {'answer':answer,'receipt':receipt,'sources':selected}


def verify_statement(answer, receipt, sources, question, analysis):
    recomputed=read_statement(sources,question,analysis)
    passed=bool(recomputed and recomputed['answer']==answer and recomputed['receipt']==receipt)
    return {'status':'PASS' if passed else 'FAIL','issues':[] if passed else [
        {'level':'evidence','detail':'Statement answer, source hashes or exact calculations failed re-verification.'}],
        'statement_verification':{'status':'PASS' if passed else 'FAIL','policy':'explicit_statement_columns_v1'}}
