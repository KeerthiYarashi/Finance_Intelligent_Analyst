import os, json, hashlib, shutil
from pathlib import Path
import datetime

source_dir = Path('finance-rag/data')
dest_dir = Path('data/raw/v1/microsoft')

def get_hash(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        while chunk := f.read(8192):
            h.update(chunk)
    return h.hexdigest()

manifest = []

mapping = {
    'PressReleaseFY26Q1.pdf': ('earnings', 'FY26_Q1_Earnings.pdf', 2026, 'Q1', 'earnings_release'),
    'PressReleaseFY26Q2.pdf': ('earnings', 'FY26_Q2_Earnings.pdf', 2026, 'Q2', 'earnings_release'),
    'PressReleaseFY26Q3.pdf': ('earnings', 'FY26_Q3_Earnings.pdf', 2026, 'Q3', 'earnings_release'),
    'PressReleaseFY26Q4.pdf': ('earnings', 'FY26_Q4_Earnings.pdf', 2026, 'Q4', 'earnings_release'),
    
    'Earning slides FY2026_Q1.pdf': ('slides', 'FY26_Q1_Slides.pdf', 2026, 'Q1', 'investor_presentation'),
    'Earning slides FY2026_Q2.pdf': ('slides', 'FY26_Q2_Slides.pdf', 2026, 'Q2', 'investor_presentation'),
    'Earning slides FY2026_Q3.pdf': ('slides', 'FY26_Q3_Slides.pdf', 2026, 'Q3', 'investor_presentation'),
    'Earning slides FY2026_Q4pdf.pdf': ('slides', 'FY26_Q4_Slides.pdf', 2026, 'Q4', 'investor_presentation'),
    
    'Microsoft 2025 Annual Report.pdf': ('annual_reports', 'FY25_Annual_Report.pdf', 2025, 'Annual', 'annual_report'),
    'FY25 Q1 Press Releases Microsoft.pdf': ('earnings', 'FY25_Q1_Earnings.pdf', 2025, 'Q1', 'earnings_release')
}

now = datetime.datetime.utcnow().isoformat() + 'Z'

for src_name, (sub_dir, dest_name, fy, q, doc_type) in mapping.items():
    src_file = source_dir / src_name
    if src_file.exists():
        dest_file = dest_dir / sub_dir / dest_name
        shutil.copy2(src_file, dest_file)
        
        doc_type_prefix = doc_type.split('_')[0]
        doc_id = f'msft_fy{str(fy)[-2:]}_{q.lower()}_{doc_type_prefix}'
        manifest.append({
            'document_id': doc_id,
            'company_id': 'microsoft',
            'company_name': 'Microsoft Corporation',
            'fiscal_year': fy,
            'quarter': q,
            'document_type': doc_type,
            'filename': dest_name,
            'filepath': str(dest_file).replace('\\\\', '/'),
            'retrieved_at': now,
            'sha256': get_hash(dest_file)
        })

with open('data/manifests/v1_dataset_manifest.json', 'w') as f:
    json.dump(manifest, f, indent=2)

print(f'Successfully copied {len(manifest)} files and generated manifest!')
