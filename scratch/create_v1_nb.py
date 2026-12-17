import nbformat as nbf

nb = nbf.v4.new_notebook()

# Section 1: Setup and Configuration
nb.cells.append(nbf.v4.new_markdown_cell("# 1. Configuration & Imports\nInitial setup for the V1 pipeline. We start by strictly loading the dataset manifest and validating the 13 source files."))

imports_cell = """import os
import json
from pathlib import Path
import pandas as pd
from IPython.display import display, Markdown

# Define paths
WORKSPACE_DIR = Path(os.getcwd())
if WORKSPACE_DIR.name == 'notebooks':
    WORKSPACE_DIR = WORKSPACE_DIR.parent
elif WORKSPACE_DIR.name != 'Finance-Intelligent-Analyst':
    print(f"Warning: Expected root dir, got {WORKSPACE_DIR}")

DATA_DIR = WORKSPACE_DIR / 'data'
RAW_DIR = DATA_DIR / 'raw' / 'v1' / 'microsoft'
MANIFEST_PATH = DATA_DIR / 'manifests' / 'v1_dataset_manifest.json'

print(f"Workspace: {WORKSPACE_DIR}")
print(f"Manifest: {MANIFEST_PATH}")
"""
nb.cells.append(nbf.v4.new_code_cell(imports_cell))

# Section 2: Dataset Manifest Loading
nb.cells.append(nbf.v4.new_markdown_cell("# 2. Load Dataset Manifest\nThe dataset must contain exactly 13 files (8 press releases, 4 slides, 1 annual report)."))

manifest_cell = """if not MANIFEST_PATH.exists():
    raise FileNotFoundError(f"Manifest not found at {MANIFEST_PATH}")

with open(MANIFEST_PATH, 'r') as f:
    manifest = json.load(f)

print(f"Loaded {len(manifest)} document entries from manifest.")
"""
nb.cells.append(nbf.v4.new_code_cell(manifest_cell))

# Section 3: Validation
nb.cells.append(nbf.v4.new_markdown_cell("# 3. Validate Manifest & Files\nEnsure all 13 files physically exist and match the manifest requirements."))

validate_cell = """import hashlib

def get_hash(path):
    h = hashlib.sha256()
    with open(path, 'rb') as file:
        while chunk := file.read(8192):
            h.update(chunk)
    return h.hexdigest()

validation_errors = []
validated_count = 0

for item in manifest:
    # Resolve absolute path from relative path in manifest
    # Relative path is formatted like "data\\raw\\v1\\microsoft\\..."
    rel_path_str = item.get('relative_path', '').replace('\\\\', '/')
    file_path = WORKSPACE_DIR / rel_path_str
    
    if not file_path.exists():
        validation_errors.append(f"Missing file: {file_path}")
        continue
        
    actual_size = os.path.getsize(file_path)
    if actual_size != item['file_size_bytes']:
        validation_errors.append(f"Size mismatch for {item['filename']}: Expected {item['file_size_bytes']}, got {actual_size}")
        continue
        
    actual_hash = get_hash(file_path)
    if actual_hash != item['sha256']:
        validation_errors.append(f"Hash mismatch for {item['filename']}")
        continue
        
    validated_count += 1

if validation_errors:
    print("VALIDATION FAILED:")
    for err in validation_errors:
        print(f" - {err}")
else:
    print(f"SUCCESS: {validated_count} files validated against manifest hashes and sizes.")
"""
nb.cells.append(nbf.v4.new_code_cell(validate_cell))

# Section 4: Document Inspection
nb.cells.append(nbf.v4.new_markdown_cell("# 4. Basic Document Inspection\nInspect PDF page counts and metadata to ensure they are readable before full parsing."))

inspection_cell = """try:
    import PyPDF2
except ImportError:
    !pip install PyPDF2
    import PyPDF2

doc_stats = []

for item in manifest:
    rel_path_str = item.get('relative_path', '').replace('\\\\', '/')
    file_path = WORKSPACE_DIR / rel_path_str
    
    try:
        with open(file_path, 'rb') as f:
            reader = PyPDF2.PdfReader(f)
            pages = len(reader.pages)
            doc_stats.append({
                'id': item['document_id'],
                'category': item['document_category'],
                'filename': item['filename'],
                'pages': pages,
                'status': 'Readable'
            })
    except Exception as e:
        doc_stats.append({
            'id': item['document_id'],
            'category': item['document_category'],
            'filename': item['filename'],
            'pages': 0,
            'status': f'Error: {e}'
        })

df_stats = pd.DataFrame(doc_stats)
display(df_stats)
"""
nb.cells.append(nbf.v4.new_code_cell(inspection_cell))

output_nb_path = 'notebooks/01_v1_financial_rag.ipynb'
nbf.write(nb, output_nb_path)
print(f"Created notebook at {output_nb_path}")
