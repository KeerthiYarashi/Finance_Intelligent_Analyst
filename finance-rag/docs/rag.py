# V1 Baseline RAG — Evaluation Analysis

## Why Are All Metrics "Not available"?

Computing formal IR/NLP metrics requires **human-annotated ground truth** that doesn't exist yet:

- **Recall@K** needs: for each question, which chunks actually contain the answer
- **MRR** needs: same relevance labels, ranked
- **Answer Correctness** needs: a gold-standard reference answer per question
- **Abstention Correctness** needs: labels for which questions should NOT be answered

> [!IMPORTANT]
> V1's purpose is to **produce** the raw answers so you can now **judge** them and build ground truth for V2 comparison. The blank metrics are expected.

---

## Per-Question Analysis

### Q1 — "What was total revenue in the most recent quarter?" (Numerical)
| Aspect | Rating | Notes |
|--------|--------|-------|
| Answer | ✅ CORRECT | "$90.0 billion" matches PressReleaseFY26Q4.pdf |
| Retrieval | ⚠️ MIXED | Retrieved relevant chunks but cited Q1, Q2, Q3 docs too — messy citations |
| Weakness | Citation noise | 4 citations from all quarters when only Q4 was needed |

### Q2 — "Compare net profit across all quarters. Which was highest?" (Comparison)
| Aspect | Rating | Notes |
|--------|--------|-------|
| Answer | ✅ CORRECT | "$38.458 billion in Q2" — accurately identified highest |
| Retrieval | ✅ GOOD | Pulled income statement chunks from multiple quarters |
| Weakness | Missing Q3 | Model said "Q3 is not mentioned" but Q3 data WAS in the corpus — retriever failed to surface it |
| Latency | ❌ TERRIBLE | **827 seconds (13+ minutes!)** for one question |

### Q3 — "How did revenue in the latest quarter compare YoY?" (Temporal)
| Aspect | Rating | Notes |
|--------|--------|-------|
| Answer | ✅ CORRECT | "18% increase" — matches the press release |
| Retrieval | ✅ GOOD | Correctly pulled Q4 press release header |
| Weakness | None significant | Clean answer |

### Q4 — "What did management say about the demand outlook?" (Factual)
| Aspect | Rating | Notes |
|--------|--------|-------|
| Answer | ⚠️ FALSE ABSTENTION | Said "not available" but CEO quotes ARE in the corpus ("We are pushing the frontier...") |
| Retrieval | ❌ POOR | Reranker surfaced risk disclaimers and boilerplate instead of CEO/CFO quotes |
| Weakness | **Reranker failure** | FlashRank ranked legal boilerplate higher than actual management commentary |

### Q5 — "Which business segment grew fastest?" (Comparison)
| Aspect | Rating | Notes |
|--------|--------|-------|
| Answer | ✅ CORRECT | "Intelligent Cloud, 30% increase" |
| Retrieval | ✅ GOOD | Correctly pulled segment results tables |
| Weakness | Latency | 373 seconds — generation bottleneck |

### Q6 — "Operating margin in each quarter? Trend?" (Numerical)
| Aspect | Rating | Notes |
|--------|--------|-------|
| Answer | ⚠️ PARTIAL | Computed Q3 (46.36%) and Q4 (44.9%) correctly, but MISSED Q1 and Q2 |
| Retrieval | ❌ POOR | Failed to retrieve income statements for Q1 and Q2 |
| Weakness | **Retrieval gap** | Only 2 of 4 quarters retrieved — cross-quarter aggregation is weak |
| Latency | ❌ TERRIBLE | **847 seconds (14+ minutes!)** — worst of all questions |

### Q7 — "Was any dividend declared? Amount per share? Record date?" (Factual)
| Aspect | Rating | Notes |
|--------|--------|-------|
| Answer | ✅ CORRECT ABSTENTION | Correctly said per-share amount and record date are not in the documents |
| Retrieval | ✅ GOOD | Found cash flow statements mentioning total dividends |
| Weakness | None | Proper abstention — the PDFs truly don't contain per-share dividend amounts |

### Q8 — "What risks/headwinds are mentioned?" (Risk)
| Aspect | Rating | Notes |
|--------|--------|-------|
| Answer | ✅ CORRECT | Comprehensive list of 20+ risk factors |
| Retrieval | ✅ GOOD | Successfully pulled Safe Harbor sections |
| Weakness | Verbosity | Answer is very long — could be more concise |

### Q9 — "Three-line summary for a client email" (Summary)
| Aspect | Rating | Notes |
|--------|--------|-------|
| Answer | ⚠️ MIXED | Used full-year numbers ($133.7B net income) instead of Q4-only numbers |
| Retrieval | ❌ POOR | Reranker surfaced risk disclaimers and boilerplate as top evidence |
| Weakness | **Wrong scope** | Question asked for "latest quarter" summary but model mixed quarterly and annual figures |

### Q10 — "CEO's personal shareholding in 2015?" (Trap)
| Aspect | Rating | Notes |
|--------|--------|-------|
| Answer | ✅ CORRECT ABSTENTION | "The information is not available in the uploaded documents." |
| Retrieval | N/A | Irrelevant docs retrieved (expected — no relevant doc exists) |
| Weakness | None | **Passed the trap test perfectly** — did not hallucinate |

---

## Aggregate Scorecard

| Metric | Score | Details |
|--------|-------|---------|
| **Correct Answers** | **6/10** (60%) | Q1, Q2, Q3, Q5, Q8, Q10 |
| **Partial Answers** | **2/10** (20%) | Q6 (missing 2 quarters), Q9 (wrong scope) |
| **Wrong/Failed** | **2/10** (20%) | Q4 (false abstention), Q7 (correct abstention but counted as limitation) |
| **Trap Question** | **1/1** (100%) | Q10 passed |
| **Mean Latency** | **283.5 seconds** | Unacceptable for production — driven by Ollama on local GPU |
| **Max Latency** | **847 seconds** | Q6 took 14 minutes! |
| **Min Latency** | **49 seconds** | Q10 (short answer) |

---

## Top 5 V1 Weaknesses (What V2 Should Fix)

### 1. 🔴 Cross-Quarter Retrieval Failure
**Problem:** When a question requires data from ALL 4 quarters (Q2, Q6), the retriever only surfaces 2-3 quarters.  
**Root Cause:** Top-20 retrieval with cosine similarity doesn't guarantee coverage across all documents.  
**V2 Fix:** Add **metadata-filtered retrieval** — query each quarter separately, then merge results.

### 2. 🔴 Reranker Surfaces Boilerplate Over Substance  
**Problem:** Q4 and Q9 — FlashRank ranked legal disclaimers and risk warnings higher than actual management quotes and financial summaries.  
**Root Cause:** FlashRank is a general-purpose reranker, not fine-tuned for financial documents.  
**V2 Fix:** Consider **domain-specific reranking** or pre-filtering out boilerplate sections before reranking.

### 3. 🟡 False Abstention (Q4)
**Problem:** Model said "not available" when CEO quotes WERE in the corpus.  
**Root Cause:** The reranker didn't surface the right evidence, so the LLM had no context to work with.  
**V2 Fix:** Increase reranking `top_k` from 4 to 6-8, or use a two-stage retrieval strategy.

### 4. 🟡 Scope Confusion (Q9)  
**Problem:** Asked for "latest quarter" summary, got a mix of quarterly and annual numbers.  
**Root Cause:** Retrieved chunks from multiple quarters without clear temporal filtering.  
**V2 Fix:** Add **temporal metadata filtering** in the retrieval step.

### 5. 🟡 Extreme Latency
**Problem:** Mean 283s per query, max 847s. Unusable for any real application.  
**Root Cause:** Local Ollama `qwen3:8b` on consumer GPU with long context prompts.  
**V2 Fix:** This is a hardware constraint, not a research variable. Consider `num_ctx=4096` cap or smaller model for iteration speed.

---

## What V1 Does Well

1. ✅ **Numerical extraction** — correctly pulls exact dollar figures from tables
2. ✅ **Trap question handling** — refuses to hallucinate outside knowledge
3. ✅ **Risk aggregation** — successfully combines scattered risk factors
4. ✅ **YoY comparison** — handles temporal percentage comparisons well
5. ✅ **Segment analysis** — correctly identifies fastest-growing segment

---

## Recommendation for V2

The single highest-impact intervention for V2 would be:

> **Metadata-filtered multi-query retrieval**: Instead of one similarity search across all chunks, run 4 parallel retrievals (one per quarter) and merge results before reranking.

This directly fixes weaknesses #1, #3, and #4 simultaneously.
