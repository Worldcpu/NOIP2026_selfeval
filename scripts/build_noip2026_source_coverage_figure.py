"""Build NOIP2026 figure 12 for source coverage and scored-source outcomes."""

from __future__ import annotations

import csv
import os
import re
from collections import defaultdict
from pathlib import Path

import matplotlib

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("MPLCONFIGDIR", str(ROOT / ".cache" / "matplotlib"))
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


INPUT = ROOT / "reports" / "data" / "reference-scores-private" / "candidate_tasks.csv"
RANKING = ROOT / "reports" / "data" / "reference-scores-private" / "ranking.csv"
OUTPUT = ROOT / "reports" / "data" / "noip2026-12-source-coverage.csv"
FIGURES = ROOT / "reports" / "public" / "figures"
CAPTION = ROOT / "reports" / "public" / "captions" / "noip2026-12.md"
TASKS = [("chord", "T1 chord"), ("brave", "T2 brave"), ("bird", "T3 bird"), ("bomb", "T4 bomb")]


def normalize_candidate_id(value: str) -> str:
    return value.replace("-", "")


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def read_rows() -> tuple[dict[str, list[dict[str, str]]], dict[str, dict[str, str]], int, int]:
    with INPUT.open(encoding="utf-8-sig", newline="") as handle:
        source_rows = list(csv.DictReader(handle))

    grouped: dict[str, list[dict[str, str]]] = defaultdict(list)
    excluded = 0
    for row in source_rows:
        normalized_id = normalize_candidate_id(row["candidate_id"])
        if not re.fullmatch(r"[A-Z]{2}\d{4}", normalized_id) or normalized_id == "AH0082":
            excluded += 1
            continue
        row["normalized_candidate_id"] = normalized_id
        grouped[row["task"]].append(row)
    ranking = {
        normalize_candidate_id(row["candidate_id"]): row
        for row in read_csv(RANKING)
        if re.fullmatch(r"[A-Z]{2}\d{4}", normalize_candidate_id(row["candidate_id"]))
        and normalize_candidate_id(row["candidate_id"]) != "AH0082"
    }
    return grouped, ranking, len(source_rows), excluded


def write_csv(rows: list[dict[str, object]]) -> None:
    with OUTPUT.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    grouped, ranking, input_n, excluded_n = read_rows()
    summary: list[dict[str, object]] = []
    for task, label in TASKS:
        task_rows = grouped[task]
        present = [row for row in task_rows if row["program"] == "True"]
        missing = [row for row in task_rows if row["program"] == "False"]
        score_field, maximum = next((field, limit) for field, limit in (("chord", 100), ("brave", 100), ("bird", 100), ("bomb", 40)) if field == task)
        scored = [ranking[row["normalized_candidate_id"]] for row in present if row["normalized_candidate_id"] in ranking]
        source_n = len(present)
        no_source_n = len(missing)
        zero_n = sum(float(row[score_field]) == 0 for row in scored)
        score_rate = float(np.mean([float(row[score_field]) / maximum for row in scored]))
        summary.append({
            "task": task,
            "label": label,
            "n": len(task_rows),
            "source_n": source_n,
            "source_share": source_n / len(task_rows),
            "no_source_n": no_source_n,
            "no_source_share": no_source_n / len(task_rows),
            "source_score_missing_n": source_n - len(scored),
            "scored_source_n": len(scored),
            "source_mean_score_rate": score_rate,
            "source_zero_n": zero_n,
            "source_zero_share": zero_n / len(scored),
            "input_rows": input_n,
            "excluded_anomalous_rows": excluded_n,
        })
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    FIGURES.mkdir(parents=True, exist_ok=True)
    CAPTION.parent.mkdir(parents=True, exist_ok=True)
    write_csv(summary)

    plt.rcParams.update({
        "font.family": "Microsoft YaHei", "font.size": 10,
        "axes.unicode_minus": False, "text.color": "#24323A",
        "axes.labelcolor": "#5E6B72", "xtick.color": "#5E6B72",
        "ytick.color": "#5E6B72", "axes.spines.top": False,
        "axes.spines.right": False, "figure.facecolor": "#FCFBF8",
        "axes.facecolor": "#FCFBF8", "savefig.facecolor": "#FCFBF8",
    })
    fig = plt.figure(figsize=(13, 6.6), dpi=180)
    fig.text(0.055, 0.94, "NOIP 2026  /  评测数据结构", color="#356BA6", fontsize=12, weight="bold")
    fig.text(0.055, 0.885, "源码覆盖与有源记录得分", fontsize=24, weight="bold", color="#24323A")
    fig.text(0.055, 0.835, "先看各题是否有源码，再看有源样本的得分表现", fontsize=10.5, color="#5E6B72")

    x = np.arange(len(TASKS))
    ax_coverage = fig.add_axes([0.12, 0.56, 0.80, 0.20])
    source_share = np.array([row["source_share"] for row in summary]) * 100
    no_source_share = np.array([row["no_source_share"] for row in summary]) * 100
    bars_source = ax_coverage.bar(x, source_share, color="#356BA6", width=0.58, label="有源")
    bars_missing = ax_coverage.bar(x, no_source_share, bottom=source_share, color="#DDE3E8", width=0.58, label="无源")
    ax_coverage.set_ylim(0, 100)
    ax_coverage.set_ylabel("全部有效记录（%）")
    ax_coverage.set_xticks(x, [label for _, label in TASKS])
    ax_coverage.tick_params(axis="x", labelbottom=False, length=0)
    ax_coverage.set_yticks([0, 50, 100])
    ax_coverage.grid(axis="y", color="#DDE3E8", linewidth=0.6)
    ax_coverage.set_axisbelow(True)
    ax_coverage.legend(frameon=False, ncol=2, loc="upper center", bbox_to_anchor=(0.5, 1.26))
    for index, row in enumerate(summary):
        ax_coverage.text(index, row["source_share"] * 50, f"有源 {row['source_n']}\n{row['source_share'] * 100:.1f}%", ha="center", va="center", fontsize=8, color="#FCFBF8")
        ax_coverage.text(index, row["source_share"] * 100 + row["no_source_share"] * 50, f"无源 {row['no_source_n']}\n{row['no_source_share'] * 100:.1f}%", ha="center", va="center", fontsize=7.5, color="#24323A")

    ax_scores = fig.add_axes([0.12, 0.18, 0.80, 0.28])
    width = 0.30
    mean_rates = np.array([row["source_mean_score_rate"] for row in summary]) * 100
    zero_shares = np.array([row["source_zero_share"] for row in summary]) * 100
    bars_mean = ax_scores.bar(x - width / 2, mean_rates, width=width, color="#356BA6", label="有源样本题目总分得分率")
    bars_zero = ax_scores.bar(x + width / 2, zero_shares, width=width, color="#D05A5A", label="有源样本题目总分零分率")
    ax_scores.set_ylim(0, max(mean_rates) * 1.32)
    ax_scores.set_ylabel("有源记录（%）")
    ax_scores.set_xticks(
        x,
        [f"{label}\nscored n={row['scored_source_n']}" for (_, label), row in zip(TASKS, summary)],
    )
    ax_scores.grid(axis="y", color="#DDE3E8", linewidth=0.6)
    ax_scores.set_axisbelow(True)
    ax_scores.legend(frameon=False, ncol=2, loc="upper center", bbox_to_anchor=(0.5, 1.22))
    for bars in (bars_mean, bars_zero):
        for bar in bars:
            ax_scores.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.7, f"{bar.get_height():.1f}%", ha="center", va="bottom", fontsize=8)

    fig.text(
        0.055,
        0.045,
        f"数据口径：candidate_tasks.csv 的 program=True/False 仅表示源码覆盖；题目总分表现连接 ranking.csv 计算。剔除异常代码 AH0082（{excluded_n} 条题目记录）。",
        fontsize=8.1,
        color="#7A858B",
    )
    fig.savefig(FIGURES / "noip2026-12.png")
    fig.savefig(FIGURES / "noip2026-12.svg")
    plt.close(fig)
    CAPTION.write_text(
        "# 图 12 源码覆盖与有源记录得分\n\n"
        "上部展示每题有源与无源记录的人数和比例。`program=True/False` 来自 candidate_tasks.csv，仅用于源码覆盖标记。"
        "下部按考生 ID 连接 ranking.csv 的整题总分，计算有源样本的题目总分得分率与零分率。"
        "candidate_tasks.csv 中 score/max_score 是单个测试点的分值，不能作为题目总分使用。"
        f"异常准考证号 AH0082 对应的 {excluded_n} 条题目记录已排除。表现指标分母为能连接到排名表的有源考生，不公开考生级数据。\n",
        encoding="utf-8",
    )
    print(f"valid_task_rows={sum(len(grouped[task]) for task, _ in TASKS)} excluded_rows={excluded_n}")


if __name__ == "__main__":
    main()
