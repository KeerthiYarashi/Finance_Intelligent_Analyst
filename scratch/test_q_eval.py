import sys
import os
sys.path.insert(0, os.path.join(os.getcwd(), 'finance-rag'))

from orchestration.financial_facts import quantities, facts, same_quantity, same_fact, table_quantities

q02_text = "Based on the provided context, the net income for Q2 FY26 was **$38.5** (in billions)."
print("Q02 text:", q02_text)
print("Q02 Quantities:", quantities(q02_text))
print("Q02 Facts:", facts(q02_text))

q12_text = "revenue growth for Windows OEM was (7)%"
print("Q12 Quantities:", quantities(q12_text))
print("Q12 Facts:", facts(q12_text))

q16_table_cell = "$ 0.83"
q16_ans = "$0.83 per share"
print("Q16 ans quantities:", quantities(q16_ans))
print("Q16 cell quantities:", quantities(q16_table_cell, per_share=True))
print("Q16 same:", same_quantity(quantities(q16_ans)[0], quantities(q16_table_cell, per_share=True)[0]))
