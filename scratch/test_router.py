import os
import sys
import json
from pathlib import Path

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'finance-rag')))

from ingestion.file_router import FileRouter, UnsupportedFormatError

def test_router():
    router = FileRouter()
    base_dir = Path(os.getcwd())
    
    # Fixtures
    fixtures_dir = base_dir / "scratch" / "fixtures"
    test_pdf = base_dir / "data" / "raw" / "v1" / "microsoft" / "press" / "FY26_Q4_PressRelease.pdf"
    test_docx = fixtures_dir / "test.docx"
    test_pptx = fixtures_dir / "test.pptx"
    test_png = fixtures_dir / "test.png"
    
    # Create unsupported file
    test_txt = fixtures_dir / "test.txt"
    with open(test_txt, "w") as f:
        f.write("Unsupported text file.")
        
    def run_test(name, path, expected_source_type):
        print(f"\n{'='*50}\n{name}: {path.name}\n{'='*50}")
        try:
            ev_list = router.ingest_file(
                file_path=str(path),
                company_id="microsoft",
                document_id="test_doc"
            )
            print(f"PASS: Extracted {len(ev_list)} Evidence objects.")
            if ev_list:
                print("Sample Evidence:")
                # Print the first evidence object that isn't empty content if possible
                sample = ev_list[0]
                for e in ev_list:
                    if e.content and len(e.content) > 5:
                        sample = e
                        break
                print(json.dumps(sample.to_dict(), indent=2))
        except UnsupportedFormatError as e:
            if expected_source_type == "unsupported":
                print(f"PASS: Correctly rejected unsupported format. Error: {e}")
            else:
                print(f"FAIL: Expected support but got error: {e}")
        except Exception as e:
            print(f"FAIL: Unexpected error: {e}")

    run_test("TEST A - Existing PDF", test_pdf, "pdf")
    run_test("TEST B - DOCX", test_docx, "docx")
    run_test("TEST C - PPTX", test_pptx, "pptx")
    run_test("TEST D - PNG (Image)", test_png, "png")
    run_test("TEST E - Unsupported format", test_txt, "unsupported")

if __name__ == "__main__":
    test_router()
