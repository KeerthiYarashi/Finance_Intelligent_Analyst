# Benchmark Card: Grounded Financial Multi-Format Evaluation Dataset (V4)

## 1. Dataset Summary
- **Dataset Name**: Finance-Intelligent-Analyst Grounded Benchmark (v4.1.0)
- **Repository Scope**: 13 Microsoft Corporate & SEC Filings (FY25 Annual Report, 8 Quarterly Press Releases FY25–FY26, 4 Investor Presentation Slide Decks FY26 Q1–Q4).
- **Total Questions**: 40
  - **DEV Split**: 10 questions (25%) — used exclusively for weight grid tuning and threshold configuration.
  - **TEST Split**: 30 questions (75%) — strictly held-out evaluation set, gated by human verification.
- **Review Organization**: Structured into 5 batches of 8 questions each in [`benchmark_review_v4.csv`](file:///d:/HACK/college/RM-IPR/Finance-Intelligent-Analyst/eval_artifacts/benchmark_review_v4.csv).

---

## 2. Category Distribution & Design Rationale

| Category Code | Category Description | DEV Count | TEST Count | Total | Target Competency Evaluated |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `a_text_table_lookup` | Direct Text / Table Lookup | 2 | 4 | 6 | GAAP revenue, net income, EPS, AI run rate extraction from primary tables and press text. |
| `b_numerical_reasoning`| Numerical Reasoning & Derivation | 2 | 4 | 6 | Arithmetic derivation (YoY growth, operating margin, tax rate, segment summation) requiring deterministic calculator. |
| `c_period_trap` | Fiscal Period Alignment Trap | 1 | 4 | 5 | Queries requesting unindexed quarters (Q3 FY24, FY24 full year, Q1 FY27, Q4 FY24) requiring temporal rejection. |
| `d_unit_trap` | Unit & Currency Traps | 1 | 4 | 5 | Traps confusing millions vs billions, percentages vs dollar amounts, or reported vs constant-currency figures. |
| `e_conflicting_source` | Cross-Format Conflict Handling | 1 | 4 | 5 | Resolving discrepancies where presentation slide highlights conflict with authoritative GAAP press release tables. |
| `f_visual_question` | Visual Figure & Chart Grounding | 1 | 4 | 5 | Chart trends, bar progressions, and visual breakdowns grounded in 77 extracted high-resolution slide charts. |
| `g_unanswerable` | Principled Abstention / Out-of-Scope | 1 | 4 | 5 | Out-of-entity (AWS, Apple, Google) or unreleased data (Xbox unit volume, executive bonuses) requiring safe abstention. |
| `h_multi_hop` | Multi-Document Cross-Quarter Hop | 1 | 4 | 5 | Queries requiring synthesis across two separate quarterly filings (e.g. Q1 FY26 and Q4 FY26). |
| **Total** | | **10** | **30** | **40** | **All 8 categories contain $\ge 3$ questions in the held-out TEST set.** |

---

## 3. Provenance and Grounding Standards
Each entry in the benchmark is fully auditable through four mandatory fields:
1. **`document`**: Exact relative path to the source filing PDF in the 13-document repository (or `None` for unanswerables).
2. **`page`**: 1-indexed physical page number of the filing where the authoritative statement appears.
3. **`exact_source_snippet_or_searches`**: Verbatim text snippet from the PDF or a 13-document regex search demonstrating 0 occurrences for unanswerable traps.
4. **`authoritative_source`**: Explicit documentation hierarchy designation (Primary Table > Audited Press Release > Slide Highlight).

---

## 4. Evaluation Rubric & Metrics
- **Answer Quality (Mutually Exclusive)**:
  - **Correct**: All required facts, values, units, and fiscal periods match normalized gold labels ($37B == $37 billion == 37,000 million).
  - **Partially Correct**: Core directional claim present but omitted granular breakdown.
  - **Incorrect**: Hallucinated metrics, wrong fiscal period, or wrong arithmetic.
  - **Correct Abstention**: Declining to answer on unanswerable traps (`answerable == False`).
  - **False Abstention**: Declining to answer on valid answerable queries (`answerable == True`).
- **Decoupled Coverage & Precision**:
  $$\text{Coverage} = \frac{\text{Answered}}{\text{Answerable Queries}}$$
  $$\text{Precision} = \frac{\text{Correct}}{\text{Answered Queries}}$$
- **Retrieval Metrics**:
  - **Strict Retrieval**: Requires the authoritative primary GAAP table or audited disclosure.
  - **Relaxed Retrieval**: Accepts any corporate filing chunk containing the verified gold fact.

---

## 5. Review Hygiene & Zero-Leakage Protocol
- The reviewer spreadsheet [`eval_artifacts/benchmark_review_v4.csv`](file:///d:/HACK/college/RM-IPR/Finance-Intelligent-Analyst/eval_artifacts/benchmark_review_v4.csv) was initialized with empty reviewer columns.
- DEV tuning (`scratch/run_dev_tuning.py`) was executed strictly on `DEV_01`–`DEV_10`.
- TEST evaluation will execute only after human review confirmation of batches.
