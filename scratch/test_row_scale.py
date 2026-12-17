import sys, os, re
sys.path.insert(0, os.path.join(os.getcwd(), 'finance-rag'))
from orchestration.financial_facts import quantities, same_quantity

line = '| Capital expenditures (in billions)                 | $24.2     | $34.9     | $37.5     | $31.9     | $41.0     |'
cells = [c.strip() for c in line.strip().strip('|').split('|')]
row_scale_match = re.search(r'\((?i:in\s+(thousands?|millions?|billions?|trillions?))\)', cells[0])
row_scale = row_scale_match[1].lower().rstrip('s') if row_scale_match else ''
print('row_scale:', row_scale)
q_source = quantities(cells[-1], default_scale=row_scale)
print('q_source:', q_source)
q_ans = quantities('$41.0 billion')
print('q_ans:', q_ans)
print('same_quantity:', same_quantity(q_ans[0], q_source[0]))
