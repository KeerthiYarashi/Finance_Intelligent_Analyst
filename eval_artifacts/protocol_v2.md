# Evaluation Protocol v2: Standardized Per-Fact Rubric & Dual Retrieval Criteria

This document defines the frozen, non-negotiable evaluation rubric applied identically across both V0 and V1 systems, incorporating co-author feedback and strict research-auditing standards.

---

## 1. Dual Retrieval Evaluation: Strict vs. Relaxed

Every retrieved candidate chunk is evaluated under two distinct criteria reported side by side:

### 1.1 Strict Retrieval Criterion
- **Definition**: A candidate chunk is counted as a relevant hit if and only if its source document filename matches the gold source document list defined in `evaluation_dataset.json` (case-normalized aliases: `PressReleaseFY26Q1.pdf` through `PressReleaseFY26Q4.pdf`).
- **Hit Condition**: $\min_{r \in \text{Ranks}} r \le k$ where $\text{source}(r) \in \text{GoldSources}$.

### 1.2 Relaxed (Content-Verified) Retrieval Criterion
- **Definition**: An alternative corporate filing (such as Microsoft FY26 Q1–Q4 Investor Presentation decks or Annual Reports) is counted as an acceptable evidence hit **only if the retrieved chunk text actually contains the gold target financial fact** (exact numeric value or metric).
- **Verification Requirement**: Document-level equivalence alone is rejected. Each accepted alternative chunk is verified by string/numerical pattern matching against the gold fact and explicitly logged in `eval_artifacts/relaxed_matches.csv` with:
  - `question_id`
  - `candidate_chunk_id`
  - `document_id`
  - `matched_text_snippet`
  - `verification_verdict` (`CONTENT_VERIFIED_MATCH` or `REJECTED_CONTENT_MISSING`)

---

## 2. Standardized Per-Fact Answer Correctness Rubric

To prevent score inflation and preserve the `Correct`, `Partial`, and `Incorrect` partitions, each query is mapped to atomic required financial facts:

| Question ID | Category | Required Facts | Required Fact Definitions & Aliases |
| :--- | :--- | :---: | :--- |
| **Q01** | direct_factual | 1 | Q4 Revenue: `["90.0", "90,007", "90 billion", "$90B"]` |
| **Q02** | direct_factual | 1 | Q2 Net Income: `["38.458", "38,458", "38.5 billion"]` |
| **Q03** | direct_factual | 1 | Q2 Capital Returned: `["12.7", "12.7 billion", "$12.7B"]` |
| **Q04** | numerical_extraction | 1 | Full-Year Revenue: `["331.8", "331,839", "331.8 billion"]` |
| **Q05** | numerical_extraction | 1 | AI Run Rate: `["37 billion", "37B", "$37"]` |
| **Q06** | numerical_reasoning | 2 | Fact 1: Multi-quarter margin trend; Fact 2: Margins ~40-45% |
| **Q07** | numerical_reasoning | 1 | Q4 YoY Growth: `["18%", "18 percent"]` |
| **Q08** | cross_quarter | 2 | Fact 1: Q2 Highest; Fact 2: Q2 value `["38,458", "38.458"]` |
| **Q09** | temporal | 2 | Fact 1: Latest is Q4; Fact 2: Value `["90", "90,007", "90.0"]` |
| **Q10** | temporal | 2 | Fact 1: Growth is 18%; Fact 2: Prior base `["76,441", "76.4"]` |
| **Q11** | segment_analysis | 2 | Fact 1: Intelligent Cloud; Fact 2: Growth ~30% |
| **Q12** | segment_analysis | 1 | Windows OEM & Devices change: `["6%", "increased 6"]` |
| **Q13** | management | 2 | Fact 1: Mentions AI frontier / investments; Fact 2: Quotes Satya Nadella |
| **Q14** | risk | 2 | Fact 1: Mentions cyber/IP/competition risks; Fact 2: Macro/regulatory |
| **Q15** | summary | 3 | Fact 1: Q4 scope; Fact 2: Revenue $90B; Fact 3: Growth 18% |
| **Q16** | abstention | 1 | Correct Abstention: Declines to state per-share dividend record date |
| **Q17** | trap | 1 | Correct Abstention: Declines out-of-scope 2015 CEO shareholding |
| **Q18** | trap | 1 | Correct Abstention: Declines out-of-scope Apple revenue |
| **Q19** | ambiguous | 2 | Fact 1: Identifies Q4; Fact 2: Revenue growth 18% |
| **Q20** | temporal | 2 | Fact 1: Most recent is Q4; Fact 2: Net income `["35,766", "35.8"]` |

### Partitioning Rules:
- **Correct**: System is not abstained, and **100% of required facts** are satisfied.
- **Partial**: System is not abstained, and **at least 1, but fewer than all** required facts are satisfied.
- **Incorrect**: System is not abstained, and **0 required facts** are satisfied, or false numerical values are generated.
- **Correct Abstention**: Query is unanswerable ($n=3$) and system abstained.
- **False Abstention**: Query is answerable ($n=17$) and system abstained.
- **Hallucination**: Query is unanswerable ($n=3$) and system attempted a factual answer.

---

## 3. Strict Application Policy
This rubric is immutable. It is implemented in `eval_artifacts/compute_metrics_v2.py` and executed identically across all runs of V0 and V1.
