import json
import sys
import os

notebook_path = "d:/HACK/college/RM-IPR/Finance-Intelligent-Analyst/notebooks/00_v0_baseline.ipynb"

with open(notebook_path, "r", encoding="utf-8") as f:
    nb = json.load(f)

# Change directory so relative paths in the notebook like '../finance-rag/data' work 
# if the user runs the notebook from the `notebooks` directory.
os.chdir("d:/HACK/college/RM-IPR/Finance-Intelligent-Analyst/notebooks")

namespace = {}
for cell in nb["cells"]:
    if cell["cell_type"] == "code":
        source = "".join(cell["source"])
        try:
            exec(source, namespace)
        except Exception as e:
            print(f"Error executing cell:\n{source}\n\n{e}")
            sys.exit(1)
