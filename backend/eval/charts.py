"""Result charts as PNG for the report (matplotlib, imported lazily; eval dependency group).

Colours follow the dataviz reference palette (light surface, for print): categorical slots in
fixed order for up to three series, a one-hue blue ramp for the ordinal risk levels, text in ink
colours. PNG metadata carries no software version, so files are stable between runs.
"""

from collections.abc import Sequence
from pathlib import Path
from typing import Any

SURFACE = "#fcfcfb"
INK, INK_2, MUTED, GRID, AXIS = "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7"
SERIES = ("#2a78d6", "#eb6834", "#1baf7a")  # blue, orange, aqua
RISK_RAMP = ("#86b6ef", "#3987e5", "#1c5cab", "#0d366b")  # LOW .. CRITICAL (ordinal)
STAGE_CODES = ("S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8")


def available() -> bool:
    try:
        import matplotlib  # noqa: F401
    except ImportError:
        return False
    return True


def draw_all(summary: dict[str, Any], rows: Sequence[dict[str, Any]], folder: Path) -> list[str]:
    """Every chart the summary has data for; returns the file names written."""
    import matplotlib

    matplotlib.use("Agg")
    folder.mkdir(parents=True, exist_ok=True)
    split = summary["meta"]["split"]
    d_table = summary["messages"]["D"]
    written = [_detection(rows, folder, split)]
    written.append(_risk(d_table["risk_distribution"], folder, split))
    written.append(_stages(d_table["stages"]["reached"]["per_label"], folder, split))
    if summary.get("sequences"):
        written.append(_next_stage(summary["sequences"]["next"], folder))
    return written


def _figure(width: float, height: float) -> tuple[Any, Any]:
    import matplotlib.pyplot as plt

    plt.rcParams.update({"font.family": "sans-serif", "font.size": 9, "svg.hashsalt": "vx"})
    fig, ax = plt.subplots(figsize=(width, height), dpi=150)
    fig.patch.set_facecolor(SURFACE)
    ax.set_facecolor(SURFACE)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(AXIS)
    ax.tick_params(colors=INK_2, length=0)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    return fig, ax


def _save(fig: Any, path: Path) -> str:
    import matplotlib.pyplot as plt

    fig.tight_layout()
    fig.savefig(path, facecolor=SURFACE, metadata={"Software": None})
    plt.close(fig)
    return path.name


def _grouped(
    ax: Any, labels: Sequence[str], series: Sequence[tuple[str, Sequence[float | None]]]
) -> None:
    """Grouped bars with a 2 px surface gap, a legend and value labels on top."""
    n = len(series)
    width = 0.8 / n
    for index, (name, values) in enumerate(series):
        xs = [i + (index - (n - 1) / 2) * width for i in range(len(labels))]
        heights = [v or 0.0 for v in values]
        bars = ax.bar(
            xs, heights, width, label=name, color=SERIES[index], edgecolor=SURFACE, linewidth=1
        )
        for bar, value in zip(bars, values, strict=True):
            text = "n/a" if value is None else f"{value:.2f}"
            ax.annotate(
                text,
                (bar.get_x() + bar.get_width() / 2, bar.get_height()),
                xytext=(0, 2),
                textcoords="offset points",
                ha="center",
                fontsize=6.5,
                color=INK_2,
            )
    ax.set_xticks(range(len(labels)), labels)
    # Rates end at 1.0; the band above it holds the legend clear of the value labels.
    ax.set_yticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
    ax.set_ylim(0, 1.3)
    ax.legend(frameon=False, labelcolor=INK_2, ncols=n, loc="upper left")


def _detection(rows: Sequence[dict[str, Any]], folder: Path, split: str) -> str:
    fig, ax = _figure(8.5, 3.6)
    labels = [_short(r["name"]) for r in rows]
    _grouped(
        ax,
        labels,
        [
            ("Precision", [r["precision"] for r in rows]),
            ("Recall", [r["recall"] for r in rows]),
            ("F1", [r["f1"] for r in rows]),
        ],
    )
    ax.set_title(f"Scam detection on the hand-labelled {split} split", color=INK, loc="left")
    return _save(fig, folder / "detection_ablation.png")


def _risk(distribution: dict[str, dict[str, int]], folder: Path, split: str) -> str:
    from matplotlib.ticker import MaxNLocator

    fig, ax = _figure(6.5, 2.6)
    ax.xaxis.set_major_locator(MaxNLocator(integer=True))
    labels = sorted(distribution)
    left = [0.0] * len(labels)
    for index, level in enumerate(("LOW", "MEDIUM", "HIGH", "CRITICAL")):
        values = [distribution[label][level] for label in labels]
        ax.barh(
            labels,
            values,
            left=left,
            color=RISK_RAMP[index],
            label=level.title(),
            edgecolor=SURFACE,
            linewidth=2,
        )
        left = [a + b for a, b in zip(left, values, strict=True)]
    ax.yaxis.grid(False)
    ax.xaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_xlabel("Messages", color=INK_2)
    ax.legend(
        frameon=False, labelcolor=INK_2, ncols=4, loc="upper center", bbox_to_anchor=(0.5, -0.32)
    )
    ax.set_title(f"Risk level per true label (full system, {split} split)", color=INK, loc="left")
    return _save(fig, folder / "risk_distribution.png")


def _stages(per_label: dict[str, dict[str, Any]], folder: Path, split: str) -> str:
    fig, ax = _figure(7.5, 3.2)
    stages = list(per_label)
    _grouped(
        ax,
        list(STAGE_CODES[: len(stages)]),
        [
            ("Precision", [per_label[s]["precision"] for s in stages]),
            ("Recall", [per_label[s]["recall"] for s in stages]),
        ],
    )
    ax.set_title(
        f'Stage "reached": precision and recall per stage (full system, {split} split)',
        color=INK,
        loc="left",
    )
    return _save(fig, folder / "stages_reached.png")


def _next_stage(table: dict[str, dict[str, float | None]], folder: Path) -> str:
    fig, ax = _figure(8.5, 3.4)
    names = list(table)
    _grouped(
        ax,
        [_short(n) for n in names],
        [
            ("Top-1", [table[n]["top1"] for n in names]),
            ("Top-2", [table[n]["top2"] for n in names]),
        ],
    )
    ax.set_title("Next-stage accuracy on sequence prefixes", color=INK, loc="left")
    return _save(fig, folder / "next_stage.png")


def _short(name: str) -> str:
    """Compact axis labels."""
    replacements = {
        "D without cross-case (own workspace)": "D, own\nworkspace",
        "Baseline: keyword filter": "Keyword\nfilter",
        "Baseline: Naive Bayes (UCI dev)": "Naive\nBayes",
        "D predictor, true current stage": "D predictor\n(true current)",
        "Baseline: prior only, true current stage": "Prior only\n(true current)",
        "Baseline: lifecycle successor, true current stage": "Lifecycle\nsuccessor",
    }
    if name in replacements:
        return replacements[name]
    if len(name) <= 2:
        return name
    return name.split(".")[0] if "." in name else name
