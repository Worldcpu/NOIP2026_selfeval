"""Build source-length versus score and cumulative-score figures 17-18."""

from __future__ import annotations

import csv
import math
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


DATA = ROOT / "reports" / "data" / "reference-scores-private"
SOURCE_LIST = ROOT / "reports" / "audits" / "source_preparation" / "available_programs.csv"
OUT = ROOT / "reports" / "data"
FIGURES = ROOT / "reports" / "public" / "figures"
CAPTIONS = ROOT / "reports" / "public" / "captions"
TASKS = [("chord", "T1 chord", "#E67E22", 100), ("brave", "T2 brave", "#7B61A8", 100), ("bird", "T3 bird", "#3A506B", 100), ("bomb", "T4 bomb", "#0B132B", 40)]


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    if not rows:
        return
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def valid_id(candidate_id: str) -> bool:
    normalized = candidate_id.replace("-", "")
    return bool(re.fullmatch(r"[A-Z]{2}\d{4}", normalized)) and normalized != "AH0082"


def parse_pair(value: str) -> tuple[float, float] | None:
    match = re.match(r"\s*([0-9.]+)\s*/\s*([0-9.]+)", value or "")
    if not match or float(match.group(2)) <= 0:
        return None
    return float(match.group(1)), float(match.group(2))


def setup() -> None:
    plt.rcParams.update({
        "font.family": "Microsoft YaHei", "font.size": 10,
        "axes.unicode_minus": False, "text.color": "#24323A",
        "axes.labelcolor": "#5E6B72", "xtick.color": "#5E6B72",
        "ytick.color": "#5E6B72", "axes.spines.top": False,
        "axes.spines.right": False, "figure.facecolor": "#FCFBF8",
        "axes.facecolor": "#FCFBF8", "savefig.facecolor": "#FCFBF8",
    })
    OUT.mkdir(parents=True, exist_ok=True)
    FIGURES.mkdir(parents=True, exist_ok=True)
    CAPTIONS.mkdir(parents=True, exist_ok=True)


def header(fig: plt.Figure, title: str, subtitle: str) -> None:
    fig.text(0.055, 0.94, "NOIP 2026  /  实现与得分", color="#356BA6", fontsize=12, weight="bold")
    fig.text(0.055, 0.885, title, fontsize=24, weight="bold", color="#24323A")
    fig.text(0.055, 0.835, subtitle, fontsize=10.5, color="#5E6B72")


def finish(fig: plt.Figure, number: int, footer: str) -> None:
    fig.text(0.055, 0.045, footer, fontsize=8.1, color="#7A858B")
    fig.savefig(FIGURES / f"noip2026-{number}.png")
    fig.savefig(FIGURES / f"noip2026-{number}.svg")
    plt.close(fig)


def write_caption(number: int, title: str, body: str) -> None:
    (CAPTIONS / f"noip2026-{number}.md").write_text(f"# 图 {number} {title}\n\n{body}\n", encoding="utf-8")


def source_score_records() -> dict[str, list[dict[str, float]]]:
    ranking = {
        row["candidate_id"].replace("-", ""): row
        for row in read_csv(DATA / "ranking.csv")
        if valid_id(row["candidate_id"])
    }
    records: dict[str, list[dict[str, float]]] = defaultdict(list)
    for row in read_csv(SOURCE_LIST):
        candidate_id = row["candidate_id"].replace("-", "")
        if not valid_id(row["candidate_id"]) or candidate_id not in ranking or not row["source_bytes"]:
            continue
        source_bytes = int(row["source_bytes"])
        score_field, maximum = next((field, limit) for field, _, _, limit in TASKS if field == row["task"])
        total_score = float(ranking[candidate_id][score_field])
        records[row["task"]].append({
            "source_bytes": source_bytes,
            "total_score": total_score,
            "score_rate": total_score / maximum,
        })
    return records


def build_length_score_figure() -> None:
    records = source_score_records()
    binned_rows: list[dict[str, object]] = []
    fig = plt.figure(figsize=(13, 6.6), dpi=180)
    header(fig, "源码长度与整题得分", "全量源码字节数与本地整题得分的观测关系，长度使用对数横轴")
    axes = [fig.add_axes([0.08 + (i % 2) * 0.47, 0.51 - (i // 2) * 0.34, 0.39, 0.22]) for i in range(4)]
    for ax, (task, label, color, maximum) in zip(axes, TASKS):
        rows = records[task]
        x = np.array([max(1, row["source_bytes"]) for row in rows], dtype=float)
        y = np.array([row["total_score"] for row in rows], dtype=float)
        hb = ax.hexbin(x, y, gridsize=34, xscale="log", mincnt=1, bins="log", cmap="Blues", linewidths=0)
        edges = np.geomspace(max(1, x.min()), x.max() * 1.001, 9)
        centers = np.sqrt(edges[:-1] * edges[1:])
        medians = []
        for index, (low, high) in enumerate(zip(edges[:-1], edges[1:])):
            mask = (x >= low) & (x < high if index < len(edges) - 2 else x <= high)
            group = y[mask]
            median = float(np.median(group)) if group.size else float("nan")
            medians.append(median)
            binned_rows.append({
                "task": task,
                "label": label,
                "source_bytes_lower": float(low),
                "source_bytes_upper": float(high),
                "n": int(group.size),
                "median_total_score": median,
                "maximum_score": maximum,
            })
        ax.plot(centers, medians, color="#E07A3F", marker="o", markersize=3, linewidth=1.7, label="长度组中位数")
        ax.set_xscale("log")
        ax.set_ylim(-maximum * 0.03, maximum * 1.08)
        ax.set_title(f"{label}  n={len(rows):,}", loc="left", color=color, weight="bold", fontsize=10)
        ax.set_xlabel("源码字节数（log）", fontsize=8)
        ax.set_ylabel("整题得分", fontsize=8)
        ax.grid(axis="y", color="#DDE3E8", linewidth=0.6)
        ax.legend(frameon=False, fontsize=7, loc="upper left")
    write_csv(OUT / "noip2026-17-source-length-score.csv", binned_rows)
    finish(fig, 17, "数据口径：全量解压源码清单中可解析 source_bytes，并按考生号连接 ranking.csv 的整题分数。橙线为源码长度对数分组的中位分；相关关系不表示代码长度导致得分变化。")
    write_caption(17, "源码长度与整题得分", "每个点云使用六边形密度显示源码长度与本地整题分数的联合分布，橙线为对数长度分组的中位数。字节数字段缺失的源码不进入图中。该关联不能解释为代码长度对得分的因果影响。")


def build_cumulative_score_figure() -> None:
    points = read_csv(DATA / "testpoints.csv")
    by_point: dict[str, dict[int, list[tuple[float, float]]]] = {task: defaultdict(list) for task, _, _, _ in TASKS}
    for row in points:
        if not valid_id(row["candidate_id"]):
            continue
        pair = parse_pair(row["score"])
        if pair:
            by_point[row["task"]][int(row["point"])].append(pair)

    output: list[dict[str, object]] = []
    fig = plt.figure(figsize=(13, 6.6), dpi=180)
    header(fig, "逐点累计平均得分", "按导出测试点顺序累加各点平均得分，同时显示累计满分上限")
    axes = [fig.add_axes([0.08 + (i % 2) * 0.47, 0.51 - (i // 2) * 0.34, 0.39, 0.22]) for i in range(4)]
    for ax, (task, label, color, _) in zip(axes, TASKS):
        point_ids = sorted(by_point[task])
        cumulative_mean = 0.0
        cumulative_max = 0.0
        xs, means, maxima = [], [], []
        for point in point_ids:
            observations = by_point[task][point]
            point_mean = float(np.mean([score for score, _ in observations]))
            point_max = float(np.mean([maximum for _, maximum in observations]))
            cumulative_mean += point_mean
            cumulative_max += point_max
            xs.append(point)
            means.append(cumulative_mean)
            maxima.append(cumulative_max)
            output.append({
                "task": task,
                "point": point,
                "n": len(observations),
                "mean_point_score": point_mean,
                "mean_point_maximum": point_max,
                "cumulative_mean_score": cumulative_mean,
                "cumulative_mean_maximum": cumulative_max,
                "cumulative_score_rate": cumulative_mean / cumulative_max if cumulative_max else 0,
            })
        ax.fill_between(xs, means, color=color, alpha=0.16)
        ax.plot(xs, means, color=color, linewidth=2, marker="o", markersize=2.6, label="累计平均得分")
        ax.plot(xs, maxima, color="#9AA7AF", linewidth=1.2, linestyle="--", label="累计满分上限")
        ax.set_title(label, loc="left", color=color, weight="bold", fontsize=10)
        ax.set_xlabel("测试点序号", fontsize=8)
        ax.set_ylabel("累计分数", fontsize=8)
        ax.grid(axis="y", color="#DDE3E8", linewidth=0.6)
        ax.legend(frameon=False, fontsize=7, loc="upper left")
    write_csv(OUT / "noip2026-18-cumulative-testpoint-scores.csv", output)
    finish(fig, 18, "数据口径：逐点平均得分和平均满分按 testpoints.csv 的 score/max_score 计算，再按导出点号顺序累计。该顺序不代表已核实的子任务先后或约束组结构。")
    write_caption(18, "逐点累计平均得分", "每点先对可解析 score/max_score 记录求平均，再按导出测试点序号累计平均得分和平均满分。由于目前没有经核对的约束组映射，曲线只描述文件中的点号顺序，不把它解释为子任务递进结构。")


def main() -> None:
    setup()
    build_length_score_figure()
    build_cumulative_score_figure()
    print("figures=17,18")


if __name__ == "__main__":
    main()
