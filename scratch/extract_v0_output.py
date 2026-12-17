import json
import os

nb_path = 'notebooks/00_v0_baseline_rag.ipynb'
out_path = r'C:\Users\Yaras\.gemini\antigravity-ide\brain\f5e69623-6192-4d43-b203-1e3093b9707a\v0_notebook_full_output.md'

with open(nb_path, 'r', encoding='utf-8') as f:
    nb = json.load(f)

with open(out_path, 'w', encoding='utf-8') as out:
    out.write('# V0 Notebook Execution Output\n\n')
    
    for i, cell in enumerate(nb.get('cells', [])):
        if cell.get('cell_type') == 'code':
            out.write(f'## Cell [{i+1}]\n\n')
            
            # Write source code
            out.write('### Source\n```python\n')
            out.write(''.join(cell.get('source', [])))
            out.write('\n```\n\n')
            
            # Write outputs
            outputs = cell.get('outputs', [])
            if not outputs:
                out.write('*(No output)*\n\n')
            else:
                out.write('### Output\n```text\n')
                for o in outputs:
                    if o.get('output_type') in ['stream']:
                        out.write(''.join(o.get('text', [])))
                    elif o.get('output_type') == 'execute_result' or o.get('output_type') == 'display_data':
                        data = o.get('data', {})
                        if 'text/plain' in data:
                            out.write(''.join(data['text/plain']))
                        if 'text/html' in data:
                            out.write('\n[HTML table/data rendered in notebook]\n')
                    elif o.get('output_type') == 'error':
                        out.write(f"{o.get('ename', '')}: {o.get('evalue', '')}\n")
                        out.write(''.join(o.get('traceback', [])))
                out.write('\n```\n\n')
            
            out.write('---\n\n')

print(f'Output written to {out_path}')
