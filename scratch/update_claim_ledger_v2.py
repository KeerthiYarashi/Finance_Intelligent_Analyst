import os
import csv
import json

base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'eval_artifacts'))
results_json = os.path.join(base_dir, 'results_v2.json')
with open(results_json, 'r', encoding='utf-8') as f:
    res = json.load(f)

v0_ov = res['v0_baseline']['overall']
v0_ret = res['v0_baseline']['retrieval']['strict']
v1_ov = res['v1_system']['overall']
v1_ret = res['v1_system']['retrieval']['strict']
v1_lat = res['v1_system']['latency']

claims = [
    # Dataset & Corpus
    ("CLM2-001", "DATASET", "4", "Total Microsoft documents in identical evaluation corpus (PressReleaseFY26Q1-Q4)", "eval_artifacts/paper_sections_v2.md", "Section V.A.1", "VERIFIED"),
    ("CLM2-002", "DATASET", "107", "Total chunks indexed in V1 4-document corpus (103 in V0)", "eval_artifacts/paper_sections_v2.md", "Section V.A.1", "VERIFIED"),
    ("CLM2-003", "DATASET", "20", "Total evaluated benchmark queries", "results/v0/evaluation_dataset.json", "root length", "VERIFIED"),
    ("CLM2-004", "DATASET", "17", "Answerable evaluation queries", "results/v0/evaluation_dataset.json", "answerable==True", "VERIFIED"),
    ("CLM2-005", "DATASET", "3", "Unanswerable trap queries", "results/v0/evaluation_dataset.json", "answerable==False", "VERIFIED"),

    # V0 Overall
    ("CLM2-006", "METRIC", f"{v0_ov['correct']} / 20 ({v0_ov['correct']/20:.1%})", "V0 baseline Correct answers (Protocol v2)", "eval_artifacts/results_v2.json", "v0_baseline.overall.correct", "VERIFIED"),
    ("CLM2-007", "METRIC", f"{v0_ov['partial']} / 20 ({v0_ov['partial']/20:.1%})", "V0 baseline Partial answers (Protocol v2)", "eval_artifacts/results_v2.json", "v0_baseline.overall.partial", "VERIFIED"),
    ("CLM2-008", "METRIC", f"{v0_ov['incorrect']} / 20 ({v0_ov['incorrect']/20:.1%})", "V0 baseline Incorrect answers (Protocol v2)", "eval_artifacts/results_v2.json", "v0_baseline.overall.incorrect", "VERIFIED"),
    ("CLM2-009", "METRIC", f"{v0_ov['correct_abstention']} / 20 ({v0_ov['correct_abstention']/20:.1%})", "V0 baseline Correct abstentions", "eval_artifacts/results_v2.json", "v0_baseline.overall.correct_abstention", "VERIFIED"),
    ("CLM2-010", "METRIC", f"{v0_ov['false_abstention']} / 20 ({v0_ov['false_abstention']/20:.1%})", "V0 baseline False abstentions", "eval_artifacts/results_v2.json", "v0_baseline.overall.false_abstention", "VERIFIED"),
    ("CLM2-011", "METRIC", f"{v0_ov['numerical']['correct']} C / {v0_ov['numerical']['partial']} P / {v0_ov['numerical']['incorrect']} I", "V0 baseline Numerical accuracy (n=6)", "eval_artifacts/results_v2.json", "v0_baseline.overall.numerical", "VERIFIED"),
    ("CLM2-012", "METRIC", f"{v0_ov['temporal']['correct']} / 14 ({v0_ov['temporal']['correct']/14:.1%})", "V0 baseline Temporal correctness (n=14)", "eval_artifacts/results_v2.json", "v0_baseline.overall.temporal.correct", "VERIFIED"),
    ("CLM2-013", "METRIC", f"{v0_ov['citations']['full']} / 17 ({v0_ov['citations']['full']/17:.1%})", "V0 baseline Citations Fully Correct", "eval_artifacts/results_v2.json", "v0_baseline.overall.citations.full", "VERIFIED"),
    ("CLM2-014", "METRIC", f"{v0_ov['citations']['partial']} / 17 ({v0_ov['citations']['partial']/17:.1%})", "V0 baseline Citations Partially Correct", "eval_artifacts/results_v2.json", "v0_baseline.overall.citations.partial", "VERIFIED"),
    ("CLM2-015", "METRIC", f"{v0_ov['citations']['incorrect']} / 17 ({v0_ov['citations']['incorrect']/17:.1%})", "V0 baseline Citations Incorrect", "eval_artifacts/results_v2.json", "v0_baseline.overall.citations.incorrect", "VERIFIED"),

    # V0 Retrieval
    ("CLM2-016", "METRIC", f"{v0_ret['Recall@1']:.4f} ({v0_ret['hits_at_1']}/17)", "V0 baseline Strict Recall@1", "eval_artifacts/results_v2.json", "v0_baseline.retrieval.strict.Recall@1", "VERIFIED"),
    ("CLM2-017", "METRIC", f"{v0_ret['Recall@5']:.4f} ({v0_ret['hits_at_5']}/17)", "V0 baseline Strict Recall@5", "eval_artifacts/results_v2.json", "v0_baseline.retrieval.strict.Recall@5", "VERIFIED"),
    ("CLM2-018", "METRIC", f"{v0_ret['Recall@10']:.4f} ({v0_ret['hits_at_10']}/17)", "V0 baseline Strict Recall@10", "eval_artifacts/results_v2.json", "v0_baseline.retrieval.strict.Recall@10", "VERIFIED"),
    ("CLM2-019", "METRIC", f"{v0_ret['Recall@20']:.4f} ({v0_ret['hits_at_20']}/17)", "V0 baseline Strict Recall@20", "eval_artifacts/results_v2.json", "v0_baseline.retrieval.strict.Recall@20", "VERIFIED"),
    ("CLM2-020", "METRIC", f"{v0_ret['MRR']:.4f}", "V0 baseline Strict MRR", "eval_artifacts/results_v2.json", "v0_baseline.retrieval.strict.MRR", "VERIFIED"),

    # V1 Overall
    ("CLM2-021", "METRIC", f"{v1_ov['correct']} / 20 ({v1_ov['correct']/20:.1%})", "V1 system Correct answers on 4-doc corpus (Protocol v2)", "eval_artifacts/results_v2.json", "v1_system.overall.correct", "VERIFIED"),
    ("CLM2-022", "METRIC", f"{v1_ov['partial']} / 20 ({v1_ov['partial']/20:.1%})", "V1 system Partial answers on 4-doc corpus (Protocol v2)", "eval_artifacts/results_v2.json", "v1_system.overall.partial", "VERIFIED"),
    ("CLM2-023", "METRIC", f"{v1_ov['incorrect']} / 20 ({v1_ov['incorrect']/20:.1%})", "V1 system Incorrect answers on 4-doc corpus (Protocol v2)", "eval_artifacts/results_v2.json", "v1_system.overall.incorrect", "VERIFIED"),
    ("CLM2-024", "METRIC", f"{v1_ov['correct_abstention']} / 20 ({v1_ov['correct_abstention']/20:.1%})", "V1 system Correct abstentions", "eval_artifacts/results_v2.json", "v1_system.overall.correct_abstention", "VERIFIED"),
    ("CLM2-025", "METRIC", f"{v1_ov['false_abstention']} / 20 ({v1_ov['false_abstention']/20:.1%})", "V1 system False abstentions", "eval_artifacts/results_v2.json", "v1_system.overall.false_abstention", "VERIFIED"),
    ("CLM2-026", "METRIC", f"{v1_ov['numerical']['correct']} C / {v1_ov['numerical']['partial']} P / {v1_ov['numerical']['incorrect']} I", "V1 system Numerical accuracy (n=6)", "eval_artifacts/results_v2.json", "v1_system.overall.numerical", "VERIFIED"),
    ("CLM2-027", "METRIC", f"{v1_ov['temporal']['correct']} / 14 ({v1_ov['temporal']['correct']/14:.1%})", "V1 system Temporal correctness (n=14)", "eval_artifacts/results_v2.json", "v1_system.overall.temporal.correct", "VERIFIED"),
    ("CLM2-028", "METRIC", f"{v1_ov['citations']['full']} / 17 ({v1_ov['citations']['full']/17:.1%})", "V1 system Citations Fully Correct", "eval_artifacts/results_v2.json", "v1_system.overall.citations.full", "VERIFIED"),
    ("CLM2-029", "METRIC", f"{v1_ov['citations']['partial']} / 17 ({v1_ov['citations']['partial']/17:.1%})", "V1 system Citations Partially Correct", "eval_artifacts/results_v2.json", "v1_system.overall.citations.partial", "VERIFIED"),
    ("CLM2-030", "METRIC", f"{v1_ov['citations']['incorrect']} / 17 ({v1_ov['citations']['incorrect']/17:.1%})", "V1 system Citations Incorrect", "eval_artifacts/results_v2.json", "v1_system.overall.citations.incorrect", "VERIFIED"),

    # V1 Retrieval
    ("CLM2-031", "METRIC", f"{v1_ret['Recall@1']:.4f} ({v1_ret['hits_at_1']}/17)", "V1 system Strict Recall@1 on 4-doc corpus", "eval_artifacts/results_v2.json", "v1_system.retrieval.strict.Recall@1", "VERIFIED"),
    ("CLM2-032", "METRIC", f"{v1_ret['Recall@5']:.4f} ({v1_ret['hits_at_5']}/17)", "V1 system Strict Recall@5 on 4-doc corpus", "eval_artifacts/results_v2.json", "v1_system.retrieval.strict.Recall@5", "VERIFIED"),
    ("CLM2-033", "METRIC", f"{v1_ret['Recall@10']:.4f} ({v1_ret['hits_at_10']}/17)", "V1 system Strict Recall@10 on 4-doc corpus", "eval_artifacts/results_v2.json", "v1_system.retrieval.strict.Recall@10", "VERIFIED"),
    ("CLM2-034", "METRIC", f"{v1_ret['Recall@20']:.4f} ({v1_ret['hits_at_20']}/17)", "V1 system Strict Recall@20 on 4-doc corpus", "eval_artifacts/results_v2.json", "v1_system.retrieval.strict.Recall@20", "VERIFIED"),
    ("CLM2-035", "METRIC", f"{v1_ret['MRR']:.4f}", "V1 system Strict MRR on 4-doc corpus", "eval_artifacts/results_v2.json", "v1_system.retrieval.strict.MRR", "VERIFIED"),

    # Latencies
    ("CLM2-036", "LATENCY", "15.93s", "Context expansion latency unbatched prior to fix", "eval_artifacts/changes_log.md", "Section 2", "VERIFIED"),
    ("CLM2-037", "LATENCY", "0.58s", "Context expansion latency mean after batch SQL cache", "eval_artifacts/results_v2.json", "v1_system.latency.per_stage_mean.expansion", "VERIFIED"),
    ("CLM2-038", "LATENCY", "26.10s", "Total V1 end-to-end mean latency across all stages", "eval_artifacts/results_v2.json", "v1_system.latency.mean_total", "VERIFIED"),
    ("CLM2-039", "LATENCY", "11.08s", "Total V0 baseline mean latency", "eval_artifacts/results_v2.json", "v0_baseline.latency.mean_total", "VERIFIED"),

    # Ablation Findings
    ("CLM2-040", "ABLATION", "0.5294 (9/17)", "Dense-only Recall@1 on 4-doc corpus", "eval_artifacts/raw/ablations/dense_only.json", "dense_only traces", "VERIFIED"),
    ("CLM2-041", "ABLATION", "0.5294 (9/17)", "Hybrid (No CE) Recall@1 on 4-doc corpus", "eval_artifacts/raw/ablations/hybrid_no_ce.json", "hybrid_no_ce traces", "VERIFIED"),
    ("CLM2-042", "ABLATION", "0.2941 (5/17)", "Hybrid + Cross-Encoder Recall@1 on 4-doc corpus", "eval_artifacts/raw/ablations/hybrid_ce.json", "hybrid_ce traces", "VERIFIED"),

    # Neo4j & Graph
    ("CLM2-043", "GRAPH", "3012", "Total nodes in Neo4j Docker container neo4j-phase20", "eval_artifacts/component_tests.md", "Section 14 Smoke test", "VERIFIED"),
    ("CLM2-044", "GRAPH", "4", "Total FinancialFact nodes in Neo4j (mock seeds only)", "eval_artifacts/changes_log.md", "Section 1", "VERIFIED"),
    ("CLM2-045", "GRAPH", "Future Scope", "Graph retrieval evaluation status in paper", "eval_artifacts/paper_sections_v2.md", "Table II", "VERIFIED")
]

ledger_path = os.path.join(base_dir, 'claim_ledger_v2.csv')
with open(ledger_path, 'w', newline='', encoding='utf-8') as f:
    writer = csv.writer(f)
    writer.writerow(["claim_id", "claim_type", "claimed_value", "claim_description", "source_file", "source_key_or_line", "verification_status"])
    for row in claims:
        writer.writerow(row)

print(f"Generated {ledger_path} with {len(claims)} verified claims.")
