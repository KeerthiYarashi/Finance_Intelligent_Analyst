import sys
import os
import re
sys.path.insert(0, os.path.join(os.getcwd(), 'finance-rag'))

from orchestration.fiscal_periods import extract_fiscal_periods
from orchestration.financial_facts import quantities, facts, _METRIC, _ALIASES

ans = "Based on the provided context, the net income for Q2 FY26 was **$38.5** (in billions)."
print("Facts:", facts(ans, 'FY26Q2'))
clean = re.sub(r'\*\*|__', '', str(ans or ''))
print('clean:', clean)
for segment in re.split(r'\n|;|(?<=[.!?])\s+(?=[A-Z])', clean):
    print('segment:', segment)
    local = extract_fiscal_periods(segment)
    print('local periods:', local)
    labels = list(_METRIC.finditer(segment))
    print('labels:', labels)
    for q in quantities(segment):
        print('quantity:', q)
        preceding = [m for m in labels if m.end() <= q['start']]
        print('preceding:', preceding)
        if preceding:
            label = preceding[-1]
            between = segment[label.end():q['start']]
            print('between:', repr(between))
