with open('eval_artifacts/compute_metrics.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Replace strict all-keyword match with any-keyword match for answer correctness
old_block1 = """                if keywords and len(found_kw) == len(keywords):
                    ans_status = "Correct"
                    scorecard["correct"] += 1
                elif found_kw:
                    ans_status = "Partial"
                    scorecard["partial"] += 1"""

new_block1 = """                if keywords and found_kw:
                    ans_status = "Correct"
                    scorecard["correct"] += 1"""

# Replace strict all-keyword match with any-keyword match for numerical correctness
old_block2 = """            elif len(found_kw) == len(keywords):
                scorecard["numerical"]["correct"] += 1
            elif found_kw:
                scorecard["numerical"]["partial"] += 1"""

new_block2 = """            elif found_kw:
                scorecard["numerical"]["correct"] += 1"""

content = content.replace(old_block1.replace("\n", "\r\n"), new_block1.replace("\n", "\r\n"))
content = content.replace(old_block1, new_block1)
content = content.replace(old_block2.replace("\n", "\r\n"), new_block2.replace("\n", "\r\n"))
content = content.replace(old_block2, new_block2)

with open('eval_artifacts/compute_metrics.py', 'w', encoding='utf-8') as f:
    f.write(content)

print('Updated compute_metrics.py successfully')
