import json
import os
import sys
import traceback

nb_path = 'notebooks/00_v0_baseline_rag.ipynb'

with open(nb_path, 'r', encoding='utf-8') as f:
    nb = json.load(f)

code_lines = []
for cell in nb.get('cells', []):
    if cell.get('cell_type') == 'code':
        for line in cell.get('source', []):
            if 'display(Image(' in line or 'from IPython' in line:
                code_lines.append('# ' + line)
            elif 'df_summary' == line.strip(): # Don't try to auto-print df in headless
                code_lines.append('# df_summary\n')
            else:
                code_lines.append(line)
        code_lines.append('\n\n')

with open('scratch/run_v0_clean.py', 'w', encoding='utf-8') as f:
    f.writelines(code_lines)

print("Generated clean python script for headless execution.")
