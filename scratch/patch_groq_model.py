import json

nb_path = 'notebooks/00_v0_baseline_rag.ipynb'

with open(nb_path, 'r', encoding='utf-8') as f:
    nb = json.load(f)

for cell in nb['cells']:
    if cell['cell_type'] == 'code':
        src = cell['source']
        for i, line in enumerate(src):
            if 'LLM_MODEL       = "llama-3.1-8b-instant"' in line:
                src[i] = 'LLM_MODEL       = "llama3-8b-8192"\n'

with open(nb_path, 'w', encoding='utf-8') as f:
    json.dump(nb, f, indent=1)

print("Notebook successfully updated to use llama3-8b-8192.")
