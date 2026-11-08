"""Paths and constants shared by every notebook."""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
NB = ROOT / "_PythonNotebook"
PARQUET = NB / "parquet"
OUTPUTS = NB / "outputs"
IMAGES = NB / "images"
VALIDATION = ROOT / "_DaxValidation"
for p in (PARQUET, OUTPUTS, IMAGES):
    p.mkdir(exist_ok=True)

TRUNCATION = pd.Timestamp("2004-01-01")
CENSOR = pd.Timestamp("2006-12-28")
MAXT = 17703
SEED = 20261108
