import os
import sys
import json
from pathlib import Path

# Add finance-rag folder to sys path so we can import its contents directly
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'finance-rag')))

from ingestion.parser import FinancialDocumentParser

def run_tests():
    parser = FinancialDocumentParser()
    base_dir = Path(os.getcwd())
    
    # Paths for specific documents
    earnings_release = base_dir / "data" / "raw" / "v1" / "microsoft" / "press" / "FY26_Q4_PressRelease.pdf"
    investor_presentation = base_dir / "data" / "raw" / "v1" / "microsoft" / "earning" / "FY26_Q4_Slides.pdf"
    manifest_path = base_dir / "data" / "manifests" / "v1_dataset_manifest.json"
    
    print("=" * 50)
    print("TEST 1: PARSE ONE EARNINGS RELEASE")
    print("=" * 50)
    try:
        ev_list_1 = parser.parse_document(
            file_path=str(earnings_release),
            company_id="microsoft",
            document_id="test_msft_fy26_q4_earnings"
        )
        print(f"PASS: Parsed {len(ev_list_1)} evidence objects.")
        print(f"Sample Evidence:")
        for ev in ev_list_1[:2]:
            print(json.dumps(ev.to_dict(), indent=2))
    except Exception as e:
        print(f"FAIL: {e}")

    print("\n" + "=" * 50)
    print("TEST 2: PARSE ONE INVESTOR PRESENTATION")
    print("=" * 50)
    try:
        ev_list_2 = parser.parse_document(
            file_path=str(investor_presentation),
            company_id="microsoft",
            document_id="test_msft_fy26_q4_slides"
        )
        print(f"PASS: Parsed {len(ev_list_2)} evidence objects.")
    except Exception as e:
        print(f"FAIL: {e}")

    print("\n" + "=" * 50)
    print("TEST 3: PARSE FULL 13-DOCUMENT DATASET")
    print("=" * 50)
    try:
        results, all_ev = parser.extract_dataset(str(manifest_path), str(base_dir))
        print("PASS: Full dataset extraction complete.")
        print("Results:")
        print(json.dumps(results, indent=2))
        
        # Save output sample to a JSON file for inspection
        with open(base_dir / "scratch" / "sample_evidence.json", "w") as f:
            json.dump([e.to_dict() for e in all_ev[:5]], f, indent=2)
            
    except Exception as e:
        print(f"FAIL: {e}")

if __name__ == "__main__":
    run_tests()
