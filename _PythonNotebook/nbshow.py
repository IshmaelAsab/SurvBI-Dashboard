"""Print the text outputs of an executed notebook (for review): python nbshow.py 01 [maxchars]"""
import sys
from pathlib import Path

import nbformat

nb_path = next(Path(__file__).parent.glob(f"{sys.argv[1]}_*.ipynb"))
limit = int(sys.argv[2]) if len(sys.argv) > 2 else 1500
nb = nbformat.read(nb_path, 4)
for i, c in enumerate(nb.cells):
    if c.cell_type != "code":
        continue
    for o in c.get("outputs", []):
        txt = o.get("text") or o.get("data", {}).get("text/plain", "")
        if o.output_type == "error":
            txt = "ERROR: " + o.get("ename", "") + " " + o.get("evalue", "")
        if txt:
            print(f"--- cell {i}\n{str(txt)[:limit]}")
