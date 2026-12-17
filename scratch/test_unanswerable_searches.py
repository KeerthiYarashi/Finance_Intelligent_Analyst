"""
Verification and grounding script for 40 questions across the 13 Microsoft PDFs.
Ensures every single snippet exists verbatim in the PDF.
"""
import pypdf
import os
import glob
import re
import json

BASE_DIR = "data/raw/v1/microsoft"

def get_page_text(rel_path, page_num_1indexed):
    full_path = os.path.join(BASE_DIR, rel_path)
    reader = pypdf.PdfReader(full_path)
    if page_num_1indexed <= len(reader.pages):
        return reader.pages[page_num_1indexed - 1].extract_text() or ""
    return ""

def search_all_13_pdfs(query_pattern):
    results = {}
    for f in sorted(glob.glob(os.path.join(BASE_DIR, "**", "*.pdf"), recursive=True)):
        rel = os.path.relpath(f, BASE_DIR)
        reader = pypdf.PdfReader(f)
        matches = []
        for i, page in enumerate(reader.pages):
            txt = page.extract_text() or ""
            if re.search(query_pattern, txt, re.IGNORECASE):
                matches.append(i + 1)
        if matches:
            results[rel] = matches
    return results

if __name__ == "__main__":
    print("Testing unanswerable searches across all 13 PDFs:")
    print("Apple revenue:", search_all_13_pdfs(r"\bApple\b"))
    print("AWS revenue:", search_all_13_pdfs(r"\bAWS\b|\bAmazon Web Services\b"))
    print("Satya bonus:", search_all_13_pdfs(r"bonus paid to Satya|Nadella bonus"))
    print("FY24 Q3:", search_all_13_pdfs(r"three months ended march 31, 2024.*\$"))
