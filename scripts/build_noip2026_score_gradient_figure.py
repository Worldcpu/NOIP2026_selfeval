"""Build NOIP2026 item-score versus rest-score gradient figure 19."""

from __future__ import annotations

import csv
import os
import re
from pathlib import Path

import matplotlib

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("MPLCONFIGDIR", str(ROOT / ".cache" / "matplotlib"))
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


RANKING = ROOT / "reports" / "data" / "reference-scores-private" / "ranking.csv"
OUT = ROOT / "reports" / "data" / "noip2026-19-score-gradient.csv"
FIGURES = ROOT / "reports" / "public" / "figures"
CAPTION = ROOT / "reports" / "public" / "captions" / "noip2026-19.md"
TASKS = [("chord", "T1 chord", "#E67A3F", 100), ("brave", "T2 brave", "#7656A3", 100), ("bird", "T3 bird", "#3A506B", 100), ("bomb", "T4 bomb", "#0B132B", 40)]


def read_rows() -> list[dict[str, str]]:
    with RANKING.open(encoding="utf-8-sig", newline="") as handle:
        return [
            row
            for row in csv.DictReader(handle)
            if re.fullmatch(r"[A-Z]{2}-?\d{4}", row["candidate_id"])
            and row["candidate_id"].replace("-", "") != "AH0082"
        ]


def write_csv(rows: list[dict[str, object]]) -> None:
    with OUT.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    rows = read_rows()
    plt.rcParams.update({
        "font.family": "Microsoft YaHei", "font.size": 10,
        "axes.unicode_minus": False, "text.color": "#24323A",
        "axes.labelcolor": "#5E6B72", "xtick.color": "#5E6B72",
        "ytick.color": "#5E6B72", "axes.spines.top": False,
        "axes.spines.right": False, "figure.facecolor": "#FCFBF8",
        "axes.facecolor": "#FCFBF8", "savefig.facecolor": "#FCFBF8",
    })
    FIGURES.mkdir(parents=True, exist_ok=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    CAPTION.parent.mkdir(parents=True, exist_ok=True)

    output: list[dict[str, object]] = []
    fig = plt.figure(figsize=(13, 6.6), dpi=180)
    fig.text(0.055, 0.94, "NOIP 2026  /  题目得分梯度", color="#356BA6", fontsize=12, weight="bold")
    fig.text(0.055, 0.885, "单题累计得分与其余题总分", fontsize=24, weight="bold", color="#24323A")
    fig.text(0.055, 0.835, "纵轴为其余三题平均总分，T4 保留每个 4 分累计测试点档位", fontsize=10.5, color="#5E6B72")
    axes = [fig.add_axes([0.08 + (i % 2) * 0.47, 0.51 - (i // 2) * 0.34, 0.39, 0.22]) for i in range(4)]

    for ax, (task, label, color, maximum) in zip(axes, TASKS):
        score_values = list(range(0, maximum + 1, 4 if task != "chord" else 5))
        if task == "bird":
            score_values = sorted(set(score_values) | {48, 76, 84, 88, 92, 96})
        points = []
        for score in score_values:
            selected = [row for row in rows if float(row[task]) == score]
            rest = [sum(float(row[field]) for field, _, _, _ in TASKS if field != task) for row in selected]
            mean_rest = float(np.mean(rest)) if rest else float("nan")
            points.append((score, mean_rest, len(rest)))
            output.append({"task": task, "item_score": score, "n": len(rest), "mean_rest_score": mean_rest, "maximum_item_score": maximum})
        xs = np.array([p[0] for p in points], dtype=float)
        ys = np.array([p[1] for p in points], dtype=float)
        mask = ~np.isnan(ys)
        ax.plot(xs[mask], ys[mask], color=color, linewidth=2.1, marker="o", markersize=3.5, label="其余题平均总分")
        for score, mean_rest, n in points:
            if n:
                ax.text(score, mean_rest, f"n={n}", fontsize=6.5, ha="center", va="bottom", color="#5E6B72")
            elif task == "bomb":
                ax.text(score, 2, "n=0", fontsize=6.5, ha="center", va="bottom", color="#9AA7AF")
        ax.set_title(label, loc="left", color=color, weight="bold", fontsize=10)
        ax.set_xlim(-maximum * 0.03, maximum * 1.03)
        ax.set_ylim(0, 300)
        if task == "bomb":
            ax.set_xticks(score_values)
        ax.set_xlabel("本题累计得分", fontsize=8)
        ax.set_ylabel("其余三题平均总分", fontsize=8)
        ax.grid(axis="y", color="#DDE3E8", linewidth=0.6)
        ax.legend(frameon=False, fontsize=7, loc="upper left")

    write_csv(output)
    fig.text(0.055, 0.045, "数据口径：ranking.csv 的整题分数；每个档位统计其余三题总分的平均值。T4 按 4 分测试点累计网格显示，未观测档位保留 n=0。", fontsize=8.1, color="#7A858B")
    fig.savefig(FIGURES / "noip2026-19.png")
    fig.savefig(FIGURES / "noip2026-19.svg")
    plt.close(fig)
    CAPTION.write_text(
        "# 图 19 单题累计得分与其余题总分\n\n"
        "横轴是单题累计得分档，纵轴是其余三题总分的平均值。T4 使用每个 4 分累计测试点档位，包含没有观测记录的档位并标注 `n=0`。"
        "该图描述分数梯度，不把同一分数档解释为唯一的算法或子任务路径。\n",
        encoding="utf-8",
    )
    print(f"rows={len(rows)} bins={len(output)}")


if __name__ == "__main__":
    main()
