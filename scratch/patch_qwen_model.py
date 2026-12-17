import json

nb_path = 'notebooks/00_v0_baseline_rag.ipynb'

with open(nb_path, 'r', encoding='utf-8') as f:
    nb = json.load(f)

for cell in nb['cells']:
    if cell['cell_type'] == 'code':
        src = cell['source']
        for i, line in enumerate(src):
            if 'LLM_MODEL       =' in line:
                src[i] = 'LLM_MODEL       = "qwen/qwen3.8-27b"\n'

with open(nb_path, 'w', encoding='utf-8') as f:
    json.dump(nb, f, indent=1)

print("Notebook successfully updated to use qwen/qwen3.8-27b.")
