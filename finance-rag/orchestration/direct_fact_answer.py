"""Extract a single reported fact; ambiguous evidence falls back to generation."""
import re
from orchestration.financial_facts import metrics, source_facts, same_quantity
from orchestration.fiscal_periods import extract_fiscal_periods


def company_matches(question, company_id):
    named=re.search(r"\b([A-Z][A-Za-z0-9&.-]*)['’]s\s+(?:total\s+|quarterly\s+)?(?:revenue|net income|operating income|earnings|profit|cash flow)\b",question)
    if not named:
        return True
    identity=re.sub(r'[^a-z0-9]','',str(company_id or '').lower())
    aliases={identity}
    if identity=='microsoft':aliases.add('msft')
    return named[1].lower() in aliases


def direct_fact_answer(question, analysis, sources, company_id=None):
    if not company_matches(question,company_id):
        return None
    if not analysis.get('direct_fact_lookup'):
        return None
    # Basis-specific requests need a richer parser than this conservative path.
    if re.search(r'non.?gaap|adjusted|constant currency|full.year|annual|year ended', question, re.I):
        return None
    requested = extract_fiscal_periods(' '.join(analysis.get('fiscal_periods') or []))
    labels = metrics(question)
    if len(requested) != 1 or len(labels) != 1:
        return None
    period = next(iter(requested))
    if 'Q' not in period:
        return None
    matches = []
    for index, source in enumerate(sources, 1):
        # Do not infer a quarterly fact from annual prose or a multi-period table.
        content = source.get('content') or ''
        if re.search(r'full.year|year ended|\bannual\b', content, re.I):
            continue
        for fact in source_facts(source):
            quantity = fact['quantity']
            raw_at = content.find(quantity['raw'].strip())
            before = content[:raw_at] if raw_at >= 0 else ''
            label_at = before.lower().rfind(fact['metric'])
            if label_at < 0 or re.search(r'non.?gaap|adjusted', before[label_at:], re.I):
                continue
            if (fact['period'] == period and fact['metric'] == labels[0]
                    and quantity['unit'] in ('amount', 'per_share')
                    and quantity['currency']):
                matches.append((index, fact))
    if not matches:
        return None
    first = matches[0][1]['quantity']
    if any(not same_quantity(first, fact['quantity']) for _, fact in matches[1:]):
        return None
    index, fact = matches[0]
    return f"{period} {fact['metric']}: {first['raw'].strip()} [SOURCE {index}]."
