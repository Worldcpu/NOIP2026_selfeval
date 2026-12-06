"""Build NOIP2026 testpoint and full-source aggregate figures 13-16."""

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


DATA = ROOT / "reports" / "data" / "reference-scores-private"
FIGURES = ROOT / "reports" / "public" / "figures"
OUT = ROOT / "reports" / "data"
CAPTIONS = ROOT / "reports" / "public" / "captions"
TASKS = [("chord", "T1 chord", "#E67E22"), ("brave", "T2 brave", "#7B61A8"), ("bird", "T3 bird", "#3A506B"), ("bomb", "T4 bomb", "#0B132B")]
STATUS_ORDER = ["AC", "WA", "TLE", "RE", "MLE", "CANNOT_RUN", "FILE_ERROR", "OTHER"]
STATUS_COLORS = ["#2F8F6B", "#D05A5A", "#C58B2A", "#7656A3", "#3A506B", "#0B132B", "#8C969D", "#B8C2C9"]


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def parse_score(value: str) -> tuple[float, float] | None:
    match = re.match(r"\s*([0-9.]+)\s*/\s*([0-9.]+)", value or "")
    if not match or float(match.group(2)) <= 0:
        return None
    return float(match.group(1)), float(match.group(2))


def parse_seconds(value: str) -> float | None:
    match = re.search(r"([0-9]+(?:\.[0-9]+)?)", value or "")
    return float(match.group(1)) if match else None


def setup() -> None:
    plt.rcParams.update({
        "font.family": "Microsoft YaHei", "font.size": 10,
        "axes.unicode_minus": False, "text.color": "#24323A",
        "axes.labelcolor": "#5E6B72", "xtick.color": "#5E6B72",
        "ytick.color": "#5E6B72", "axes.spines.top": False,
        "axes.spines.right": False, "figure.facecolor": "#FCFBF8",
        "axes.facecolor": "#FCFBF8", "savefig.facecolor": "#FCFBF8",
    })
    FIGURES.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    CAPTIONS.mkdir(parents=True, exist_ok=True)


def header(fig: plt.Figure, title: str, subtitle: str) -> None:
    fig.text(0.055, 0.94, "NOIP 2026  /  测试点与源码", color="#356BA6", fontsize=12, weight="bold")
    fig.text(0.055, 0.885, title, fontsize=24, weight="bold", color="#24323A")
    fig.text(0.055, 0.835, subtitle, fontsize=10.5, color="#5E6B72")


def finish(fig: plt.Figure, number: int, footer: str) -> None:
    fig.text(0.055, 0.045, footer, fontsize=8.1, color="#7A858B")
    fig.savefig(FIGURES / f"noip2026-{number}.png")
    fig.savefig(FIGURES / f"noip2026-{number}.svg")
    plt.close(fig)


def caption(number: int, title: str, body: str) -> None:
    (CAPTIONS / f"noip2026-{number}.md").write_text(f"# 图 {number} {title}\n\n{body}\n", encoding="utf-8")


def main() -> None:
    setup()
    points = read_csv(DATA / "testpoints.csv")
    by_task_point: defaultdict[tuple[str, int], list[dict[str, object]]] = defaultdict(list)
    for row in points:
        parsed = parse_score(row["score"])
        by_task_point[(row["task"], int(row["point"]))].append({
            **row,
            "score_pair": parsed,
            "seconds": parse_seconds(row["time"]),
        })

    score_rows: list[dict[str, object]] = []
    score_matrix: dict[str, list[float]] = {}
    for task, _, _ in TASKS:
        max_point = max(point for (item, point) in by_task_point if item == task)
        rates = []
        for point in range(1, max_point + 1):
            values = [row["score_pair"] for row in by_task_point[(task, point)] if row["score_pair"]]
            rate = float(np.mean([score / maximum for score, maximum in values])) if values else float("nan")
            rates.append(rate)
            score_rows.append({"task": task, "point": point, "n": len(values), "mean_score_rate": rate})
        score_matrix[task] = rates
    write_csv(OUT / "noip2026-13-testpoint-score-rates.csv", score_rows)

    fig = plt.figure(figsize=(13, 6.6), dpi=180)
    header(fig, "逐测试点得分率", "每个单元格展示该题该测试点的平均得分率，括号内为可解析得分记录数")
    axes = [fig.add_axes([0.08 + (i % 2) * 0.47, 0.51 - (i // 2) * 0.34, 0.39, 0.22]) for i in range(4)]
    for ax, (task, label, color) in zip(axes, TASKS):
        values = np.array([score_matrix[task]], dtype=float) * 100
        image = ax.imshow(values, cmap="YlGnBu", vmin=0, vmax=100, aspect="auto")
        ax.set_title(label, loc="left", color=color, weight="bold", fontsize=10)
        ax.set_yticks([])
        point_count = len(score_matrix[task])
        point_ns = [next(row["n"] for row in score_rows if row["task"] == task and row["point"] == index + 1) for index in range(point_count)]
        ax.set_xticks(range(point_count), [f"{i}\n{n:,}" for i, n in zip(range(1, point_count + 1), point_ns)], fontsize=5.2)
        ax.set_xlabel("测试点 / 有效记录数 n", fontsize=7)
        for index, value in enumerate(values[0]):
            ax.text(index, 0, f"{value:.0f}%", ha="center", va="center", fontsize=6.5, color="#FCFBF8" if value > 55 else "#24323A")
        ax.tick_params(length=0)
        ax.spines[:].set_visible(False)
    colorbar = fig.colorbar(image, ax=axes, fraction=0.02, pad=0.02)
    colorbar.set_label("平均得分率（%）")
    finish(fig, 13, "数据口径：testpoints.csv 中可解析的 score/max_score；状态仍保留在原始数据，未将 CANNOT_RUN 重新归因于选手。点号按导出顺序显示，尚未映射到约束组名称。")
    caption(13, "逐测试点得分率", "逐点平均得分率按题目满分归一化。括号内为可解析分数的记录数，图中不推断测试点对应的子任务语义。")

    time_rows: list[dict[str, object]] = []
    time_series: dict[str, tuple[list[float], list[float]]] = {}
    for task, _, _ in TASKS:
        max_point = max(point for (item, point) in by_task_point if item == task)
        medians, p90s = [], []
        for point in range(1, max_point + 1):
            values = [row["seconds"] for row in by_task_point[(task, point)] if row["seconds"] is not None]
            median = float(np.median(values)) if values else float("nan")
            p90 = float(np.percentile(values, 90)) if values else float("nan")
            medians.append(median)
            p90s.append(p90)
            time_rows.append({"task": task, "point": point, "n": len(values), "median_seconds": median, "p90_seconds": p90})
        time_series[task] = (medians, p90s)
    write_csv(OUT / "noip2026-14-testpoint-time.csv", time_rows)
    fig = plt.figure(figsize=(13, 6.6), dpi=180)
    header(fig, "逐测试点运行时间", "每题显示运行时间中位数与 P90，单位为秒")
    axes = [fig.add_axes([0.08 + (i % 2) * 0.47, 0.51 - (i // 2) * 0.34, 0.39, 0.22]) for i in range(4)]
    for ax, (task, label, color) in zip(axes, TASKS):
        medians, p90s = time_series[task]
        points_x = np.arange(1, len(medians) + 1)
        ax.plot(points_x, medians, color=color, linewidth=1.8, marker="o", markersize=3, label="中位数")
        ax.plot(points_x, p90s, color="#E07A3F", linewidth=1.4, linestyle="--", marker="o", markersize=2.5, label="P90")
        ax.set_title(label, loc="left", color=color, weight="bold", fontsize=10)
        ax.set_xlabel("测试点", fontsize=8)
        ax.set_ylabel("秒", fontsize=8)
        ax.grid(axis="y", color="#DDE3E8", linewidth=0.6)
        ax.legend(frameon=False, fontsize=7, loc="upper left")
    finish(fig, 14, "数据口径：testpoints.csv 的 time 字段，按测试点汇总；只描述本地导出运行时间，不等于官方机器上的独立性能测量。")
    caption(14, "逐测试点运行时间", "曲线分别为每个测试点的运行时间中位数和第 90 百分位。缺失或不可解析的时间不进入该点时间统计。")

    status_rows: list[dict[str, object]] = []
    for task, _, _ in TASKS:
        max_point = max(point for (item, point) in by_task_point if item == task)
        for point in range(1, max_point + 1):
            point_rows = by_task_point[(task, point)]
            counts = {status: sum(row["status"] == status for row in point_rows) for status in STATUS_ORDER}
            total = len(point_rows)
            status_rows.append({"task": task, "point": point, "n": total, **{f"{status}_share": counts[status] / total for status in STATUS_ORDER}})
    write_csv(OUT / "noip2026-15-testpoint-status.csv", status_rows)
    fig = plt.figure(figsize=(13, 6.6), dpi=180)
    header(fig, "逐测试点评测状态", "状态按测试点统计，Watcher/CANNOT_RUN 保留为独立状态")
    axes = [fig.add_axes([0.08 + (i % 2) * 0.47, 0.51 - (i // 2) * 0.34, 0.39, 0.22]) for i in range(4)]
    for ax, (task, label, color) in zip(axes, TASKS):
        subset = [row for row in status_rows if row["task"] == task]
        xx = np.arange(1, len(subset) + 1)
        bottom = np.zeros(len(subset))
        for status, status_color in zip(STATUS_ORDER, STATUS_COLORS):
            values = np.array([row[f"{status}_share"] for row in subset]) * 100
            ax.bar(xx, values, bottom=bottom, color=status_color, width=0.82, label=status)
            bottom += values
        ax.set_title(label, loc="left", color=color, weight="bold", fontsize=10)
        ax.set_ylim(0, 100)
        ax.set_xlabel("测试点", fontsize=8)
        ax.set_ylabel("比例（%）", fontsize=8)
        ax.grid(axis="y", color="#DDE3E8", linewidth=0.6)
        ax.set_axisbelow(True)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, ncol=4, frameon=False, loc="lower center", bbox_to_anchor=(0.5, 0.03))
    finish(fig, 15, "数据口径：每个测试点内按 status 统计比例；CANNOT_RUN 保留为评测状态，不自动改写为 WA 或 TLE。")
    caption(15, "逐测试点评测状态", "每题单独展示测试点状态构成。状态图不解释异常由选手代码还是评测环境引起，Watcher/CANNOT_RUN 仅作为导出状态保留。")

    source_rows = read_csv(ROOT / "reports" / "audits" / "source_preparation" / "available_programs.csv")
    length_rows: list[dict[str, object]] = []
    length_values: dict[str, list[int]] = {}
    for task, _, _ in TASKS:
        values = [int(row["source_bytes"]) for row in source_rows if row["task"] == task and row["source_bytes"] != ""]
        length_values[task] = values
        empty_n = sum(row["task"] == task and row["source_bytes"] == "0" for row in source_rows)
        length_rows.append({
            "task": task,
            "n_with_length": len(values),
            "missing_length_n": sum(row["task"] == task and row["source_bytes"] == "" for row in source_rows),
            "empty_source_n": empty_n,
            "median_bytes": float(np.median(values)),
            "p90_bytes": float(np.percentile(values, 90)),
            "max_bytes": max(values),
        })
    write_csv(OUT / "noip2026-16-source-length-summary.csv", length_rows)
    fig = plt.figure(figsize=(13, 6.6), dpi=180)
    header(fig, "四题源代码长度分布", "全量解压源码清单中可解析 source_bytes 的文件，纵轴为 KiB（对数刻度）")
    axes = [fig.add_axes([0.08 + (i % 2) * 0.47, 0.51 - (i // 2) * 0.34, 0.39, 0.22]) for i in range(4)]
    for ax, (task, label, color) in zip(axes, TASKS):
        values = np.sort(np.array(length_values[task], dtype=float))[::-1] / 1024
        x_percent = np.linspace(0, 100, len(values))
        ax.plot(x_percent, values, color=color, linewidth=1.9)
        ax.fill_between(x_percent, values, 0.001, color=color, alpha=0.10)
        stats = next(row for row in length_rows if row["task"] == task)
        ax.text(0.98, 0.93, f"P50={stats['median_bytes'] / 1024:.2f} KiB\nP90={stats['p90_bytes'] / 1024:.2f} KiB\n0B={stats['empty_source_n']}", transform=ax.transAxes, ha="right", va="top", fontsize=8, color="#5E6B72")
        ax.set_title(label, loc="left", color=color, weight="bold", fontsize=10)
        ax.set_xlabel("从长到短的累计百分位", fontsize=8)
        ax.set_ylabel("源码长度 / KiB", fontsize=8)
        ax.set_yscale("log")
        ax.grid(axis="y", color="#DDE3E8", linewidth=0.6)
    finish(fig, 16, "数据口径：全量解压源码清单的 source_bytes，包含注释与空白；source_bytes 为空的记录不进入长度曲线，缺失数量写入汇总表。源码长度不等于代码质量或算法复杂度。")
    caption(16, "四题源代码长度分布", "按题目展示全量解压源码中有可解析字节数的文件长度排序曲线。纵轴使用对数刻度以容纳极端长文件，缺失长度字段不强行记为 0。")
    print(f"testpoint_rows={len(points)} source_rows={len(source_rows)}")


if __name__ == "__main__":
    main()
