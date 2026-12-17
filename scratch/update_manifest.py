import os
import json
import hashlib
from pathlib import Path
import datetime

base_dir = Path('data/raw/v1/microsoft')
press_dir = base_dir / 'press'
manifest_path = Path('data/manifests/v1_dataset_manifest.json')

# 1. Rename files with spaces
for f in press_dir.glob('*.pdf'):
    if ' ' in f.name:
        new_name = f.name.replace(' _Press Releases', '_PressRelease').replace(' ', '')
        f.rename(press_dir / new_name)

# 2. Generate Manifest
manifest = []

def get_hash(path):
    h = hashlib.sha256()
    with open(path, 'rb') as file:
        while chunk := file.read(8192):
            h.update(chunk)
    return h.hexdigest()

now = datetime.datetime.utcnow().isoformat() + 'Z'

# Map subdirectory to document category
category_map = {
    'annual_reports': 'annual_report',
    'earning': 'investor_presentation',
    'press': 'earnings_release'
}

for root, _, files in os.walk(base_dir):
    for filename in files:
        if not filename.endswith('.pdf'):
            continue
            
        file_path = Path(root) / filename
        rel_path = file_path.relative_to('.')
        
        # Parse metadata from filename
        # Expected names: FY25_Annual_Report.pdf, FY26_Q1_Slides.pdf, FY25_Q1_PressRelease.pdf
        parts = filename.replace('.pdf', '').split('_')
        fy_str = parts[0] # e.g. FY25
        fiscal_year = int("20" + fy_str[2:])
        
        if 'Annual' in filename:
            quarter = 'Annual'
        else:
            quarter = parts[1] # e.g. Q1
            
        category_dir = file_path.parent.name
        doc_category = category_map.get(category_dir, 'unknown')
        
        doc_id = f'msft_fy{str(fiscal_year)[-2:]}_{quarter.lower()}_{doc_category.split("_")[0]}'
        
        manifest.append({
            'document_id': doc_id,
            'company_id': 'microsoft',
            'company_name': 'Microsoft Corporation',
            'fiscal_year': fiscal_year,
            'quarter': quarter,
            'document_category': doc_category,
            'filename': filename,
            'relative_path': str(rel_path).replace('\\\\', '/'),
            'file_type': 'pdf',
            'file_size_bytes': os.path.getsize(file_path),
            'dataset_version': 'v1',
            'retrieved_at': now,
            'sha256': get_hash(file_path)
        })

with open(manifest_path, 'w') as f:
    json.dump(manifest, f, indent=2)

print(f'Successfully renamed files and generated manifest with {len(manifest)} files.')
