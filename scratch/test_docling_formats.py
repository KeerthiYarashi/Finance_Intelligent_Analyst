import json
import os
from pathlib import Path
from docling.document_converter import DocumentConverter

def test_docling():
    converter = DocumentConverter()
    base_dir = Path(os.path.dirname(__file__)) / "fixtures"
    
    files = ["test.docx", "test.pptx", "test.png"]
    
    for f in files:
        try:
            print(f"\n--- Testing {f} ---")
            conv_result = converter.convert(str(base_dir / f))
            doc = conv_result.document
            
            for item, level in doc.iterate_items():
                element_type = type(item).__name__.lower()
                content = item.text if hasattr(item, "text") else "No text"
                print(f"[{element_type}] -> {content[:50]}")
                
                if item.prov and len(item.prov) > 0:
                    prov = item.prov[0]
                    page_no = prov.page_no
                    print(f"  page_no: {page_no}")
        except Exception as e:
            print(f"FAILED: {e}")

if __name__ == "__main__":
    test_docling()
