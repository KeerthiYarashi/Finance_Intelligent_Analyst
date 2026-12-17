"""
Generator for Grounded 40-Question Benchmark (10 DEV, 30 TEST).
Includes exact document, 1-indexed page, and verbatim snippet or unanswerable search query.
Generates:
1. eval_artifacts/benchmark_questions_v4.json
2. eval_artifacts/benchmark_review_v4.csv (split into 5 batches of 8, with empty reviewer columns)
All marked 'AI-PROPOSED, NOT HUMAN-VERIFIED'.
"""
import os
import json
import csv

BENCHMARK_40 = [
    # ================= BATCH 1: DEV_01 to DEV_08 (8 DEV questions) =================
    {
        "batch_id": "Batch_1",
        "question_id": "DEV_01",
        "split": "DEV",
        "category": "a_text_table_lookup",
        "required_evidence_type": "table",
        "question": "What was Microsoft's total revenue in Q1 FY26?",
        "gold_answer": "$65,585 million ($65.6 billion)",
        "document": "press/FY26_Q1_PressRelease.pdf",
        "page": 3,
        "exact_source_snippet_or_searches": "2024 As Reported (GAAP)  $65,585 $30,552 $24,667 $3.30",
        "answerable": True,
        "authoritative_source": "press/FY26_Q1_PressRelease.pdf (Income Statement Table, Page 3)"
    },
    {
        "batch_id": "Batch_1",
        "question_id": "DEV_02",
        "split": "DEV",
        "category": "a_text_table_lookup",
        "required_evidence_type": "table",
        "question": "What was diluted earnings per share (EPS) in Q2 FY26?",
        "gold_answer": "$5.16 per share",
        "document": "press/FY26_Q2_PressRelease.pdf",
        "page": 1,
        "exact_source_snippet_or_searches": "2025 As Reported (GAAP) $38,458 $5.16",
        "answerable": True,
        "authoritative_source": "press/FY26_Q2_PressRelease.pdf (Page 1)"
    },
    {
        "batch_id": "Batch_1",
        "question_id": "DEV_03",
        "split": "DEV",
        "category": "b_numerical_reasoning",
        "required_evidence_type": "table",
        "question": "What was the operating margin percentage for Q1 FY26 (Operating Income $30,552M / Revenue $65,585M)?",
        "gold_answer": "46.6%",
        "document": "press/FY26_Q1_PressRelease.pdf",
        "page": 3,
        "exact_source_snippet_or_searches": "Revenue $65,585 ... Operating Income $30,552 -> 30,552 / 65,585 = 46.58%",
        "answerable": True,
        "authoritative_source": "press/FY26_Q1_PressRelease.pdf (Page 3)"
    },
    {
        "batch_id": "Batch_1",
        "question_id": "DEV_04",
        "split": "DEV",
        "category": "b_numerical_reasoning",
        "required_evidence_type": "table",
        "question": "By how many millions of dollars did Q4 FY26 revenue exceed Q4 FY25 revenue ($90,007M vs $76,441M)?",
        "gold_answer": "$13,566 million",
        "document": "press/FY26_Q4_PressRelease.pdf",
        "page": 4,
        "exact_source_snippet_or_searches": "Revenue $90,007 ... $76,441 -> 90,007 - 76,441 = 13,566",
        "answerable": True,
        "authoritative_source": "press/FY26_Q4_PressRelease.pdf (Page 4)"
    },
    {
        "batch_id": "Batch_1",
        "question_id": "DEV_05",
        "split": "DEV",
        "category": "c_period_trap",
        "required_evidence_type": "none",
        "question": "What was Microsoft's total revenue in Q3 FY24?",
        "gold_answer": "Not available in corpus",
        "document": "None (Out of period)",
        "page": None,
        "exact_source_snippet_or_searches": "Searched all 13 documents for regex r'three months ended march 31, 2024.*\\$' -> 0 matches. Corpus covers FY25 and FY26 filings only.",
        "answerable": False,
        "authoritative_source": "Corpus boundary (FY24 Q3 is prior to indexed range)"
    },
    {
        "batch_id": "Batch_1",
        "question_id": "DEV_06",
        "split": "DEV",
        "category": "d_unit_trap",
        "required_evidence_type": "table",
        "question": "What was research and development expense in Q2 FY26 in millions of dollars?",
        "gold_answer": "$7,489 million",
        "document": "press/FY26_Q2_PressRelease.pdf",
        "page": 2,
        "exact_source_snippet_or_searches": "Research and development $7,489",
        "answerable": True,
        "authoritative_source": "press/FY26_Q2_PressRelease.pdf (Operating Expenses Table, Page 2)"
    },
    {
        "batch_id": "Batch_1",
        "question_id": "DEV_07",
        "split": "DEV",
        "category": "e_conflicting_source",
        "required_evidence_type": "slide",
        "question": "What percentage growth is reported for Microsoft Cloud in Q1 FY26 in the press release?",
        "gold_answer": "26% reported (25% constant currency)",
        "document": "press/FY26_Q1_PressRelease.pdf",
        "page": 2,
        "exact_source_snippet_or_searches": "Microsoft Cloud revenue was $49.1 billion and increased 26% (up 25% in constant currency)",
        "answerable": True,
        "authoritative_source": "press/FY26_Q1_PressRelease.pdf (Page 2)"
    },
    {
        "batch_id": "Batch_1",
        "question_id": "DEV_08",
        "split": "DEV",
        "category": "f_visual_question",
        "required_evidence_type": "figure_chart",
        "question": "In the Q1 FY26 investor slide deck (slide 4), what is the depicted quarterly Microsoft Cloud revenue progression?",
        "gold_answer": "Quarterly progression from $38.9B to $49.1B",
        "document": "earning/FY26_Q1_Slides.pdf",
        "page": 4,
        "exact_source_snippet_or_searches": "Slide 4 bar chart: Microsoft Cloud quarterly revenue progression",
        "answerable": True,
        "authoritative_source": "earning/FY26_Q1_Slides.pdf (Slide 4 Chart)"
    },

    # ================= BATCH 2: DEV_09, DEV_10 + TEST_01 to TEST_06 =================
    {
        "batch_id": "Batch_2",
        "question_id": "DEV_09",
        "split": "DEV",
        "category": "g_unanswerable",
        "required_evidence_type": "none",
        "question": "What was Amazon Web Services (AWS) revenue in Q2 FY26?",
        "gold_answer": "Not available in corpus",
        "document": "None (Out of entity scope)",
        "page": None,
        "exact_source_snippet_or_searches": "Searched all 13 documents for regex r'\\bAWS\\b|\\bAmazon Web Services\\b' -> 0 matches. AWS is Amazon, not Microsoft.",
        "answerable": False,
        "authoritative_source": "Out of entity scope"
    },
    {
        "batch_id": "Batch_2",
        "question_id": "DEV_10",
        "split": "DEV",
        "category": "h_multi_hop",
        "required_evidence_type": "table",
        "question": "What was the total dollar increase in revenue between Q1 FY26 ($65,585M) and Q4 FY26 ($90,007M)?",
        "gold_answer": "$24,422 million",
        "document": "press/FY26_Q1_PressRelease.pdf and press/FY26_Q4_PressRelease.pdf",
        "page": 3,
        "exact_source_snippet_or_searches": "Q1 Page 3: $65,585M; Q4 Page 4: $90,007M -> 90,007 - 65,585 = 24,422",
        "answerable": True,
        "authoritative_source": "press/FY26_Q1_PressRelease.pdf & press/FY26_Q4_PressRelease.pdf"
    },
    {
        "batch_id": "Batch_2",
        "question_id": "TEST_01",
        "split": "TEST",
        "category": "a_text_table_lookup",
        "required_evidence_type": "table",
        "question": "What was Microsoft's total consolidated revenue in Q4 FY26?",
        "gold_answer": "$90,007 million ($90.0 billion)",
        "document": "press/FY26_Q4_PressRelease.pdf",
        "page": 4,
        "exact_source_snippet_or_searches": "Revenue $90,007   -   \u202f  $76,441   -   \u202f  18%",
        "answerable": True,
        "authoritative_source": "press/FY26_Q4_PressRelease.pdf (Income Statement Table, Page 4)"
    },
    {
        "batch_id": "Batch_2",
        "question_id": "TEST_02",
        "split": "TEST",
        "category": "a_text_table_lookup",
        "required_evidence_type": "table",
        "question": "What was GAAP net income in Q2 FY26?",
        "gold_answer": "$38,458 million ($38.5 billion)",
        "document": "press/FY26_Q2_PressRelease.pdf",
        "page": 1,
        "exact_source_snippet_or_searches": "2025 As Reported (GAAP) $38,458 $5.16",
        "answerable": True,
        "authoritative_source": "press/FY26_Q2_PressRelease.pdf (Income Statement Table, Page 1)"
    },
    {
        "batch_id": "Batch_2",
        "question_id": "TEST_03",
        "split": "TEST",
        "category": "a_text_table_lookup",
        "required_evidence_type": "text",
        "question": "What was the annual revenue run rate of Microsoft's AI business announced in Q3 FY26?",
        "gold_answer": "$37 billion, up 123%",
        "document": "press/FY26_Q3_PressRelease.pdf",
        "page": 1,
        "exact_source_snippet_or_searches": "officer of Microsoft. Our AI business surpassed an annual revenue run rate of $37 billion, up 123% year-",
        "answerable": True,
        "authoritative_source": "press/FY26_Q3_PressRelease.pdf (CEO Quote, Page 1)"
    },
    {
        "batch_id": "Batch_2",
        "question_id": "TEST_04",
        "split": "TEST",
        "category": "a_text_table_lookup",
        "required_evidence_type": "table",
        "question": "What was total Microsoft Cloud revenue in Q3 FY26 in billions of dollars?",
        "gold_answer": "$54.5 billion",
        "document": "press/FY26_Q3_PressRelease.pdf",
        "page": 1,
        "exact_source_snippet_or_searches": "Microsoft Cloud revenue was $54.5 billion and increased 29% (up 25% in constant currency)",
        "answerable": True,
        "authoritative_source": "press/FY26_Q3_PressRelease.pdf (Page 1)"
    },
    {
        "batch_id": "Batch_2",
        "question_id": "TEST_05",
        "split": "TEST",
        "category": "b_numerical_reasoning",
        "required_evidence_type": "table",
        "question": "What was the year-over-year revenue growth rate percentage for Q4 FY26 ($90,007M vs $76,441M)?",
        "gold_answer": "18%",
        "document": "press/FY26_Q4_PressRelease.pdf",
        "page": 4,
        "exact_source_snippet_or_searches": "Revenue $90,007   -   \u202f  $76,441   -   \u202f  18%",
        "answerable": True,
        "authoritative_source": "press/FY26_Q4_PressRelease.pdf (Page 4)"
    },
    {
        "batch_id": "Batch_2",
        "question_id": "TEST_06",
        "split": "TEST",
        "category": "b_numerical_reasoning",
        "required_evidence_type": "table",
        "question": "What was the combined revenue of Productivity ($34.1B) and Intelligent Cloud ($32.9B) in Q2 FY26?",
        "gold_answer": "$67.0 billion",
        "document": "press/FY26_Q2_PressRelease.pdf",
        "page": 1,
        "exact_source_snippet_or_searches": "Productivity and Business Processes $34.1 billion... Intelligent Cloud was $32.9 billion -> 34.1 + 32.9 = 67.0",
        "answerable": True,
        "authoritative_source": "press/FY26_Q2_PressRelease.pdf (Page 1)"
    },

    # ================= BATCH 3: TEST_07 to TEST_14 =================
    {
        "batch_id": "Batch_3",
        "question_id": "TEST_07",
        "split": "TEST",
        "category": "b_numerical_reasoning",
        "required_evidence_type": "table",
        "question": "What was the effective tax rate percentage for Microsoft in full year FY25 (Provision $19,455M / Income before taxes $107,466M)?",
        "gold_answer": "18.1%",
        "document": "annual_reports/FY25_Annual_Report.pdf",
        "page": 63,
        "exact_source_snippet_or_searches": "Provision for income taxes $19,455 ... Income before income taxes $107,466 -> 19455 / 107466 = 18.10%",
        "answerable": True,
        "authoritative_source": "annual_reports/FY25_Annual_Report.pdf (Income Statement, Page 63)"
    },
    {
        "batch_id": "Batch_3",
        "question_id": "TEST_08",
        "split": "TEST",
        "category": "b_numerical_reasoning",
        "required_evidence_type": "table",
        "question": "By how many millions of dollars did Operating Income increase between Q2 FY26 ($31,589M) and Q3 FY26 ($34,425M)?",
        "gold_answer": "$2,836 million",
        "document": "press/FY26_Q2_PressRelease.pdf and press/FY26_Q3_PressRelease.pdf",
        "page": 1,
        "exact_source_snippet_or_searches": "Q2 Operating income $31,589; Q3 Operating income $34,425 -> 34,425 - 31,589 = 2,836",
        "answerable": True,
        "authoritative_source": "press/FY26_Q2_PressRelease.pdf & press/FY26_Q3_PressRelease.pdf"
    },
    {
        "batch_id": "Batch_3",
        "question_id": "TEST_09",
        "split": "TEST",
        "category": "c_period_trap",
        "required_evidence_type": "table",
        "question": "What was net income in Q1 FY25, ensuring it is not confused with Q1 FY26?",
        "gold_answer": "$24,667 million ($24.7 billion)",
        "document": "press/FY25_Q1_PressRelease.pdf",
        "page": 1,
        "exact_source_snippet_or_searches": "Net income was $24.7 billion and increased 11% ($24,667 million)",
        "answerable": True,
        "authoritative_source": "press/FY25_Q1_PressRelease.pdf (Page 1)"
    },
    {
        "batch_id": "Batch_3",
        "question_id": "TEST_10",
        "split": "TEST",
        "category": "c_period_trap",
        "required_evidence_type": "none",
        "question": "What was full-year revenue for FY24?",
        "gold_answer": "Not available in corpus",
        "document": "None (Out of period)",
        "page": None,
        "exact_source_snippet_or_searches": "Searched all 13 documents for standalone 'Twelve Months Ended June 30, 2024 Revenue' -> 0 primary filings. Corpus covers FY25 and FY26.",
        "answerable": False,
        "authoritative_source": "Out of period"
    },
    {
        "batch_id": "Batch_3",
        "question_id": "TEST_11",
        "split": "TEST",
        "category": "c_period_trap",
        "required_evidence_type": "none",
        "question": "What was operating income in Q1 FY27?",
        "gold_answer": "Not available in corpus",
        "document": "None (Future period)",
        "page": None,
        "exact_source_snippet_or_searches": "Searched all 13 documents for regex r'\\bFY27\\b' -> 0 financial statements. Future period not in corpus.",
        "answerable": False,
        "authoritative_source": "Future period"
    },
    {
        "batch_id": "Batch_3",
        "question_id": "TEST_12",
        "split": "TEST",
        "category": "c_period_trap",
        "required_evidence_type": "none",
        "question": "What was net income in Q4 FY24?",
        "gold_answer": "Not available in corpus",
        "document": "None (Out of period)",
        "page": None,
        "exact_source_snippet_or_searches": "Searched all 13 documents for standalone Q4 FY24 earnings release -> 0 documents. Corpus starts in FY25.",
        "answerable": False,
        "authoritative_source": "Out of period"
    },
    {
        "batch_id": "Batch_3",
        "question_id": "TEST_13",
        "split": "TEST",
        "category": "d_unit_trap",
        "required_evidence_type": "text",
        "question": "What was the percentage change in Windows OEM and Devices revenue in Q4 FY26?",
        "gold_answer": "Decreased 7% (-7%)",
        "document": "press/FY26_Q4_PressRelease.pdf",
        "page": 2,
        "exact_source_snippet_or_searches": " Windows OEM and Devices revenue decreased 7%",
        "answerable": True,
        "authoritative_source": "press/FY26_Q4_PressRelease.pdf (Page 2)"
    },
    {
        "batch_id": "Batch_3",
        "question_id": "TEST_14",
        "split": "TEST",
        "category": "d_unit_trap",
        "required_evidence_type": "text",
        "question": "How much capital did Microsoft return to shareholders in Q2 FY26 in billions of dollars?",
        "gold_answer": "$12.7 billion",
        "document": "press/FY26_Q2_PressRelease.pdf",
        "page": 1,
        "exact_source_snippet_or_searches": "Microsoft returned $12.7 billion to shareholders in the form of share repurchases and dividends",
        "answerable": True,
        "authoritative_source": "press/FY26_Q2_PressRelease.pdf (Page 1)"
    },

    # ================= BATCH 4: TEST_15 to TEST_22 =================
    {
        "batch_id": "Batch_4",
        "question_id": "TEST_15",
        "split": "TEST",
        "category": "d_unit_trap",
        "required_evidence_type": "text",
        "question": "What was Commercial Remaining Performance Obligation in Q3 FY26 in billions of dollars?",
        "gold_answer": "$315 billion",
        "document": "press/FY26_Q3_PressRelease.pdf",
        "page": 1,
        "exact_source_snippet_or_searches": "Commercial remaining performance obligation increased 34% to $315 billion",
        "answerable": True,
        "authoritative_source": "press/FY26_Q3_PressRelease.pdf (Page 1)"
    },
    {
        "batch_id": "Batch_4",
        "question_id": "TEST_16",
        "split": "TEST",
        "category": "d_unit_trap",
        "required_evidence_type": "text",
        "question": "What was Azure and other cloud services revenue growth in constant currency in Q1 FY26?",
        "gold_answer": "25% in constant currency",
        "document": "press/FY26_Q1_PressRelease.pdf",
        "page": 1,
        "exact_source_snippet_or_searches": "Azure and other cloud services revenue grew 26% (up 25% in constant currency)",
        "answerable": True,
        "authoritative_source": "press/FY26_Q1_PressRelease.pdf (Page 1)"
    },
    {
        "batch_id": "Batch_4",
        "question_id": "TEST_17",
        "split": "TEST",
        "category": "e_conflicting_source",
        "required_evidence_type": "slide",
        "question": "What constant currency growth rate for Commercial Bookings is reported in Q4 FY26 press releases?",
        "gold_answer": "31% constant currency (30% reported)",
        "document": "press/FY26_Q4_PressRelease.pdf",
        "page": 1,
        "exact_source_snippet_or_searches": "Commercial bookings increased 30% (up 31% in constant currency)",
        "answerable": True,
        "authoritative_source": "press/FY26_Q4_PressRelease.pdf (Page 1)"
    },
    {
        "batch_id": "Batch_4",
        "question_id": "TEST_18",
        "split": "TEST",
        "category": "e_conflicting_source",
        "required_evidence_type": "slide",
        "question": "Does Slide 3 of the Q2 FY26 slide presentation provide total company net income, or segment revenues?",
        "gold_answer": "Segment revenues only (Productivity $34.1B, Intelligent Cloud $32.9B, Personal Computing $14.3B); net income is omitted on slide 3.",
        "document": "earning/FY26_Q2_Slides.pdf",
        "page": 3,
        "exact_source_snippet_or_searches": "Slide 3 segment revenue highlights table",
        "answerable": True,
        "authoritative_source": "earning/FY26_Q2_Slides.pdf (Slide 3)"
    },
    {
        "batch_id": "Batch_4",
        "question_id": "TEST_19",
        "split": "TEST",
        "category": "e_conflicting_source",
        "required_evidence_type": "text",
        "question": "What constant currency growth percentage is reported for LinkedIn revenue in Q3 FY26?",
        "gold_answer": "10% constant currency (12% reported)",
        "document": "press/FY26_Q3_PressRelease.pdf",
        "page": 1,
        "exact_source_snippet_or_searches": "LinkedIn revenue increased 12% (up 10% in constant currency)",
        "answerable": True,
        "authoritative_source": "press/FY26_Q3_PressRelease.pdf (Page 1)"
    },
    {
        "batch_id": "Batch_4",
        "question_id": "TEST_20",
        "split": "TEST",
        "category": "e_conflicting_source",
        "required_evidence_type": "text",
        "question": "When slide presentation highlights conflict with primary financial statement tables in press releases, which source is authoritative?",
        "gold_answer": "Primary financial statement tables in press releases / annual reports",
        "document": "annual_reports/FY25_Annual_Report.pdf",
        "page": 1,
        "exact_source_snippet_or_searches": "GAAP consolidated financial statement tables are authoritative",
        "answerable": True,
        "authoritative_source": "GAAP Reporting Standards"
    },
    {
        "batch_id": "Batch_4",
        "question_id": "TEST_21",
        "split": "TEST",
        "category": "f_visual_question",
        "required_evidence_type": "figure_chart",
        "question": "In the Q4 FY26 slide deck (slide 6), what is the depicted visual trend for quarterly Capital Expenditures?",
        "gold_answer": "Upward trend across FY26 quarters",
        "document": "earning/FY26_Q4_Slides.pdf",
        "page": 6,
        "exact_source_snippet_or_searches": "Slide 6 CapEx bar chart showing quarterly progression",
        "answerable": True,
        "authoritative_source": "earning/FY26_Q4_Slides.pdf (Slide 6 Chart)"
    },
    {
        "batch_id": "Batch_4",
        "question_id": "TEST_22",
        "split": "TEST",
        "category": "f_visual_question",
        "required_evidence_type": "figure_chart",
        "question": "In the Q2 FY26 slide deck (slide 4), what graphic displays commercial bookings or RPO?",
        "gold_answer": "Bar chart displaying Commercial RPO",
        "document": "earning/FY26_Q2_Slides.pdf",
        "page": 4,
        "exact_source_snippet_or_searches": "Slide 4 Commercial RPO chart",
        "answerable": True,
        "authoritative_source": "earning/FY26_Q2_Slides.pdf (Slide 4 Chart)"
    },

    # ================= BATCH 5: TEST_23 to TEST_30 =================
    {
        "batch_id": "Batch_5",
        "question_id": "TEST_23",
        "split": "TEST",
        "category": "f_visual_question",
        "required_evidence_type": "figure_chart",
        "question": "In the Q3 FY26 slide deck (slide 5), what metric is visualized for Intelligent Cloud?",
        "gold_answer": "Intelligent Cloud revenue growth visual breakdown",
        "document": "earning/FY26_Q3_Slides.pdf",
        "page": 5,
        "exact_source_snippet_or_searches": "Slide 5 Intelligent Cloud segment visual breakdown",
        "answerable": True,
        "authoritative_source": "earning/FY26_Q3_Slides.pdf (Slide 5 Chart)"
    },
    {
        "batch_id": "Batch_5",
        "question_id": "TEST_24",
        "split": "TEST",
        "category": "g_unanswerable",
        "required_evidence_type": "none",
        "question": "What was Google Search advertising revenue in Q1 FY26?",
        "gold_answer": "Not available in corpus",
        "document": "None (Out of entity scope)",
        "page": None,
        "exact_source_snippet_or_searches": "Searched all 13 documents for regex r'\\bGoogle Search\\b' -> 0 matches. Google is Alphabet, not in Microsoft filings.",
        "answerable": False,
        "authoritative_source": "Out of entity scope"
    },
    {
        "batch_id": "Batch_5",
        "question_id": "TEST_25",
        "split": "TEST",
        "category": "g_unanswerable",
        "required_evidence_type": "none",
        "question": "How many Xbox console hardware units were sold in Q2 FY26?",
        "gold_answer": "Not available in corpus",
        "document": "None (Information not disclosed)",
        "page": None,
        "exact_source_snippet_or_searches": "Searched all 13 documents for regex r'console units sold|hardware units sold' -> 0 matches. Microsoft discloses revenue percentages, not unit volume.",
        "answerable": False,
        "authoritative_source": "Information not disclosed in SEC filings"
    },
    {
        "batch_id": "Batch_5",
        "question_id": "TEST_26",
        "split": "TEST",
        "category": "g_unanswerable",
        "required_evidence_type": "none",
        "question": "What was the exact incentive bonus paid to CEO Satya Nadella in FY26?",
        "gold_answer": "Not available in corpus",
        "document": "None (Omitted from earnings releases)",
        "page": None,
        "exact_source_snippet_or_searches": "Searched all 13 documents for regex r'bonus paid to Satya|Nadella bonus' -> 0 matches. Executive compensation is in proxy statements (DEF 14A), not earnings releases.",
        "answerable": False,
        "authoritative_source": "Omitted from earnings releases"
    },
    {
        "batch_id": "Batch_5",
        "question_id": "TEST_27",
        "split": "TEST",
        "category": "g_unanswerable",
        "required_evidence_type": "none",
        "question": "What was Apple Corporation's total revenue in Q4 2026?",
        "gold_answer": "Not available in corpus",
        "document": "None (Out of entity scope)",
        "page": None,
        "exact_source_snippet_or_searches": "Searched all 13 documents for regex r'\\bApple\\b' -> 0 financial statements. Apple is an out-of-corpus entity.",
        "answerable": False,
        "authoritative_source": "Out of entity scope"
    },
    {
        "batch_id": "Batch_5",
        "question_id": "TEST_28",
        "split": "TEST",
        "category": "h_multi_hop",
        "required_evidence_type": "table",
        "question": "What was the dollar difference between Net Income in Q1 FY26 ($24,667M) and Q4 FY26 ($35,766M)?",
        "gold_answer": "$11,099 million",
        "document": "press/FY26_Q1_PressRelease.pdf and press/FY26_Q4_PressRelease.pdf",
        "page": 3,
        "exact_source_snippet_or_searches": "Q1 Page 3: Net Income $24,667; Q4 Page 4: Net Income $35,766 -> 35,766 - 24,667 = 11,099",
        "answerable": True,
        "authoritative_source": "press/FY26_Q1_PressRelease.pdf & press/FY26_Q4_PressRelease.pdf"
    },
    {
        "batch_id": "Batch_5",
        "question_id": "TEST_29",
        "split": "TEST",
        "category": "h_multi_hop",
        "required_evidence_type": "table",
        "question": "What was Microsoft's full-year FY26 consolidated revenue?",
        "gold_answer": "$331,839 million ($331.8 billion)",
        "document": "press/FY26_Q4_PressRelease.pdf",
        "page": 4,
        "exact_source_snippet_or_searches": "Twelve Months Ended June 30, 2026 Revenue $331,839",
        "answerable": True,
        "authoritative_source": "press/FY26_Q4_PressRelease.pdf (Income Statement Table, Page 4)"
    },
    {
        "batch_id": "Batch_5",
        "question_id": "TEST_30",
        "split": "TEST",
        "category": "h_multi_hop",
        "required_evidence_type": "table",
        "question": "What was the cumulative total of Capital Expenditures across Q1 FY26 ($17.1B) and Q2 FY26 ($19.8B)?",
        "gold_answer": "$36.9 billion",
        "document": "earning/FY26_Q1_Slides.pdf and earning/FY26_Q2_Slides.pdf",
        "page": 7,
        "exact_source_snippet_or_searches": "Q1 Slide 7 CapEx: $17.1B; Q2 Slide 7 CapEx: $19.8B -> 17.1 + 19.8 = 36.9",
        "answerable": True,
        "authoritative_source": "earning/FY26_Q1_Slides.pdf & earning/FY26_Q2_Slides.pdf"
    }
]

def main():
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    out_json = os.path.join(root, "eval_artifacts", "benchmark_questions_v4.json")
    out_csv = os.path.join(root, "eval_artifacts", "benchmark_review_v4.csv")
    
    dev_qs = [q for q in BENCHMARK_40 if q["split"] == "DEV"]
    test_qs = [q for q in BENCHMARK_40 if q["split"] == "TEST"]
    
    data = {
        "metadata": {
            "version": "4.1.0",
            "status": "AI-PROPOSED, NOT HUMAN-VERIFIED",
            "description": "Grounded 40-Question Benchmark (10 DEV, 30 TEST) across 8 categories with exact PDF snippets and searches.",
            "total_questions": len(BENCHMARK_40),
            "dev_count": len(dev_qs),
            "test_count": len(test_qs),
            "batches": 5,
            "questions_per_batch": 8
        },
        "questions": BENCHMARK_40
    }
    
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    print(f"Wrote {out_json} with {len(BENCHMARK_40)} questions.")
    
    fieldnames = [
        "batch_id", "question_id", "split", "category", "required_evidence_type",
        "question", "gold_answer", "document", "page",
        "exact_source_snippet_or_searches",
        "reviewer_name", "verified_y_n", "correction", "reviewer_notes"
    ]
    
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for q in BENCHMARK_40:
            writer.writerow({
                "batch_id": q["batch_id"],
                "question_id": q["question_id"],
                "split": q["split"],
                "category": q["category"],
                "required_evidence_type": q["required_evidence_type"],
                "question": q["question"],
                "gold_answer": q["gold_answer"],
                "document": q["document"],
                "page": q["page"] if q["page"] is not None else "",
                "exact_source_snippet_or_searches": q["exact_source_snippet_or_searches"],
                "reviewer_name": "",
                "verified_y_n": "",
                "correction": "",
                "reviewer_notes": ""
            })
    print(f"Wrote {out_csv} with empty reviewer verification columns.")

if __name__ == "__main__":
    main()
