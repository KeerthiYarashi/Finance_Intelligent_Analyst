"""
Run Manifest Builder for Finance Intelligent Analyst.
Records reproducible run metadata:
- git commit
- config flags, weights, prompt hashes
- LLM/VLM model names and parameters
- Corpus file hashes (SHA-256)
- Random seed
"""
import os
import sys
import json
import hashlib
import subprocess
import glob
from datetime import datetime

def get_git_commit(cwd=None):
    try:
        res = subprocess.run(["git", "rev-parse", "HEAD"], cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=True)
        return res.stdout.strip()
    except Exception as e:
        return f"UNKNOWN_{e}"

def compute_corpus_manifest(corpus_dir="data/raw/v1/microsoft"):
    files = glob.glob(os.path.join(corpus_dir, "**", "*.pdf"), recursive=True)
    manifest = {}
    for f in sorted(files):
        rel_path = os.path.relpath(f, os.path.dirname(corpus_dir))
        sha = hashlib.sha256()
        with open(f, "rb") as fp:
            while chunk := fp.read(65536):
                sha.update(chunk)
        manifest[rel_path] = {
            "size_bytes": os.path.getsize(f),
            "sha256": sha.hexdigest(),
            "basename": os.path.basename(f)
        }
    return manifest

def compute_config_hash(config_dict):
    canonical = json.dumps(config_dict, sort_keys=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

def build_manifest(run_id, model_name, seed=42, temperature=0.0, extra_flags=None):
    root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    git_commit = get_git_commit(root_dir)
    corpus = compute_corpus_manifest(os.path.join(root_dir, "data", "raw", "v1", "microsoft"))
    
    config = {
        "rrf_k": 60,
        "weights": {
            "period_match": 1.25,
            "primary_table": 1.15,
            "press_release": 1.10,
            "slide_summary": 0.95,
            "conflicting_period": 0.85
        },
        "retrieval_flags": {
            "use_cross_encoder": False,
            "filter_empty_chunks": True,
            "period_alignment": True
        },
        "validator_flags": {
            "strict_period_check": True,
            "hard_fail_temporal_mismatch": True
        },
        "model": {
            "name": model_name,
            "temperature": temperature,
            "seed": seed
        }
    }
    if extra_flags:
        config.update(extra_flags)
        
    cfg_hash = compute_config_hash(config)
    
    manifest = {
        "run_id": run_id,
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "git_commit": git_commit,
        "config_hash": cfg_hash,
        "config": config,
        "corpus_manifest": corpus,
        "total_corpus_files": len(corpus)
    }
    return manifest

if __name__ == "__main__":
    m = build_manifest("dev_test_v1", "qwen/qwen3.8-27b", seed=42)
    out_path = os.path.join(os.path.dirname(__file__), "run_manifest.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(m, f, indent=2)
    print(f"Built run manifest at {out_path} with {m['total_corpus_files']} corpus files, commit: {m['git_commit'][:8]}")
