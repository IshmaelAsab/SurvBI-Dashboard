"""Build notebooks from nbsrc/*.py (jupytext percent format) and execute them top to bottom.

    .venv\\Scripts\\python.exe _PythonNotebook\\run_notebooks.py            # all notebooks
    .venv\\Scripts\\python.exe _PythonNotebook\\run_notebooks.py 01 02      # selected
"""
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
PY = sys.executable


def run(prefix_filter=None):
    srcs = sorted((HERE / "nbsrc").glob("[0-9][0-9]_*.py"))
    if prefix_filter:
        srcs = [s for s in srcs if s.name[:2] in prefix_filter]
    for src in srcs:
        nb = HERE / (src.stem + ".ipynb")
        t0 = time.time()
        subprocess.run([PY, "-m", "jupytext", "--to", "ipynb", "--output", str(nb), str(src)], check=True,
                       capture_output=True)
        res = subprocess.run([PY, "-m", "jupyter", "nbconvert", "--to", "notebook", "--execute", "--inplace",
                              "--ExecutePreprocessor.timeout=7200", "--ExecutePreprocessor.kernel_name=python3", str(nb)],
                             cwd=HERE, capture_output=True, text=True)
        status = "OK" if res.returncode == 0 else "FAILED"
        print(f"{src.stem}: {status} in {time.time() - t0:.0f}s", flush=True)
        if res.returncode != 0:
            print(res.stderr[-3000:])
            sys.exit(1)


if __name__ == "__main__":
    run(sys.argv[1:] or None)
