# 🔒 V1 DATASET SPECIFICATION

## 1. COMPANY SELECTION
* **Company:** Microsoft Corporation (Ticker: MSFT)
* **Reason:** Microsoft's financial reporting is extremely rigorous, standardized, and publicly available. They consistently report on complex segment data (e.g., Intelligent Cloud, Productivity and Business Processes), making it the perfect V1 test candidate for tabular extraction, cross-quarter reasoning, and hierarchical structure.

---

## 2. EXACT DOCUMENTS REQUIRED

We will construct a bounded dataset for FY2025 and FY2026.

### Quarterly Earnings Press Releases
- `data/raw/v1/msft/FY25_Q1_Earnings.pdf`
- `data/raw/v1/msft/FY25_Q2_Earnings.pdf`
- `data/raw/v1/msft/FY25_Q3_Earnings.pdf`
- `data/raw/v1/msft/FY25_Q4_Earnings.pdf`
- `data/raw/v1/msft/FY26_Q1_Earnings.pdf`
- `data/raw/v1/msft/FY26_Q2_Earnings.pdf`
- `data/raw/v1/msft/FY26_Q3_Earnings.pdf`
- `data/raw/v1/msft/FY26_Q4_Earnings.pdf`

### Annual Reports (10-K)
- `data/raw/v1/msft/FY25_10K_Annual.pdf`
- `data/raw/v1/msft/FY26_10K_Annual.pdf`

### Investor Presentations
- `data/raw/v1/msft/FY25_Investor_Deck.pdf`
- `data/raw/v1/msft/FY26_Investor_Deck.pdf`

---

## 3. EXACT FOLDER STRUCTURE
```text
data/
├── manifests/
│   └── v1_dataset_manifest.json
├── processed/
│   └── v1/
└── raw/
    └── v1/
        └── microsoft/
            ├── annual_reports/
            │   └── FY25_Annual_Report.pdf
            ├── earning/
            │   ├── FY26_Q1_Slides.pdf
            │   ├── FY26_Q2_Slides.pdf
            │   ├── FY26_Q3_Slides.pdf
            │   └── FY26_Q4_Slides.pdf
            └── press/
                ├── FY25_Q1_PressRelease.pdf
                ├── FY26_Q1_PressRelease.pdf
                ├── FY26_Q2_PressRelease.pdf
                ├── FY26_Q3_PressRelease.pdf
                └── FY26_Q4_PressRelease.pdf
```

---

## 4. EXACT METADATA SCHEMA (`v1_dataset_manifest.json`)
Every document MUST be registered in the manifest before ingestion.

```json
[
  {
    "document_id": "msft_fy26_q4_earnings",
    "company_id": "msft",
    "company_name": "Microsoft Corporation",
    "fiscal_year": 2026,
    "quarter": "Q4",
    "period_end": "2026-06-30",
    "document_type": "earnings_release",
    "filename": "FY26_Q4_Earnings.pdf",
    "source_url": "https://www.microsoft.com/en-us/investor/earnings/FY-2026-Q4",
    "retrieved_at": "2026-10-05T00:00:00Z",
    "sha256": "<hash>"
  }
]
```

---

## 5. EXACT DATASET VALIDATION CHECKLIST
Before moving to Phase 2 (Dataset Inspection), the dataset must pass this programmatic checklist:

- [ ] **Accessibility:** Every registered file exists in `data/raw/v1/msft/` and opens without corruption.
- [ ] **Completeness:** The manifest contains exactly 12 documents (8 quarterly, 2 annual, 2 presentations).
- [ ] **Metadata Alignment:** Extracted `fiscal_year` and `quarter` precisely match the filename naming convention.
- [ ] **Uniqueness:** No two files share the same `sha256` hash (no duplicates).
- [ ] **Provenance:** Every document has a valid `source_url`.

---

## 6. EVALUATION QUESTION CATEGORIES (Phase 24 Foundation)
The V1 Evaluation dataset will strictly test the following capabilities against the MSFT corpus:

1. **Direct Fact:** "Who is the CEO of Microsoft?"
2. **Exact Number:** "What was Microsoft's revenue in Q4 FY2026?"
3. **Table Extraction:** "What was the operating income for the Intelligent Cloud segment in Q4 FY2026?"
4. **Cross-Quarter:** "Did revenue increase from Q3 FY2026 to Q4 FY2026?"
5. **Comparison:** "How does FY2026 annual revenue compare to FY2025 annual revenue?"
6. **Calculation:** "What was the year-over-year revenue growth percentage for Q4 FY2026?"
7. **Segment Reasoning:** "Which business segment generated the most revenue in FY2026?"
8. **Chart/Visual (Multimodal):** "Based on the FY26 Investor Deck, what is the trend in Azure growth?"
9. **Follow-Up (Memory):** "And what about the previous quarter?" (Assuming previous question established context).
10. **Ambiguous Query (Rewrite):** "What was their income?" (System must ask for clarification or rewrite to 'Microsoft Net Income').
11. **Unsupported Question (Abstention):** "What are Microsoft's projected earnings for FY2030?" (System must gracefully abstain).
