"""Chart standards: validated colour-blind-safe categorical palette (fixed order, never cycled),
single y-axis, thin marks, direct labels for up to four series (legend otherwise), recessive grid."""
from __future__ import annotations

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np

from .config import IMAGES

# Validated with the dataviz validator (light surface #fcfcfb): all checks pass; contrast < 3:1 for
# slots 3-5, so every chart carries direct labels or a legend.
PALETTE = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300"]
INK, INK2, GRID, SURFACE = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"
RISK = "#d03b3b"          # reserved: critical / risk highlights only
NEUTRAL = "#8a8985"


def style():
    mpl.rcParams.update({
        "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
        "font.family": "DejaVu Sans", "font.size": 9, "axes.titlesize": 11, "axes.titleweight": "bold",
        "axes.titlelocation": "left", "axes.labelcolor": INK2, "axes.edgecolor": NEUTRAL, "xtick.color": INK2,
        "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
        "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True, "lines.linewidth": 2,
        "legend.frameon": False, "axes.prop_cycle": mpl.cycler(color=PALETTE), "figure.dpi": 110,
        "text.parse_math": False,   # "$30-$39" must render as currency, not mathtext
    })


def save(fig, nb: int, name: str):
    path = IMAGES / f"{nb:02d}_{name}.png"
    fig.savefig(path, dpi=150, bbox_inches="tight")
    return path


def label_lines(ax, xs, ys, labels, colors, min_gap=0.035, fmt=None, dx=0.01):
    """Direct labels at the right end of lines, nudged apart so they never overlap."""
    lo, hi = ax.get_ylim()
    span = hi - lo
    order = np.argsort(ys)
    placed = []
    for i in order:
        y = ys[i]
        if placed and (y - placed[-1]) / span < min_gap:
            y = placed[-1] + min_gap * span
        placed.append(y)
        txt = labels[i] if fmt is None else f"{labels[i]} {fmt(ys[i])}"
        ax.annotate(txt, xy=(xs[i], y), xytext=(6, 0), textcoords="offset points", color=INK, fontsize=8.5,
                    va="center", ha="left", annotation_clip=False)
        ax.plot([xs[i]], [ys[i]], marker="o", ms=4, color=colors[i], clip_on=False)
    return ax


def pct(ax, axis="y", decimals=0):
    fmt = mpl.ticker.PercentFormatter(1.0, decimals=decimals)
    (ax.yaxis if axis == "y" else ax.xaxis).set_major_formatter(fmt)


def thousands(ax, axis="y"):
    f = mpl.ticker.FuncFormatter(lambda v, _: f"{v / 1e6:.1f}M" if abs(v) >= 1e6 else (f"{v / 1e3:.0f}K" if abs(v) >= 1e3 else f"{v:.0f}"))
    (ax.yaxis if axis == "y" else ax.xaxis).set_major_formatter(f)
