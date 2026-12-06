"""Build NOIP2026 province-level aggregate figures 8-11."""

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


DATA = ROOT / "reports" / "data" / "reference-scores-private" / "ranking.csv"
OUT = ROOT / "reports" / "data"
FIGURES = ROOT / "reports" / "public" / "figures"
CAPTIONS = ROOT / "reports" / "public" / "captions"
TASKS = [("chord", "T1 chord", "#E67E22", 100), ("brave", "T2 brave", "#7B61A8", 100), ("bird", "T3 bird", "#3A506B", 100), ("bomb", "T4 bomb", "#0B132B", 40)]
PROVINCES = {
    "AH": "安徽", "BJ": "北京", "FJ": "福建", "GD": "广东", "GZ": "贵州",
    "HA": "河南", "HB": "湖北", "HE": "河北", "HL": "黑龙江", "HN": "湖南",
    "JS": "江苏", "JX": "江西", "LN": "辽宁", "SC": "四川", "SD": "山东",
    "SH": "上海", "SN": "陕西", "SX": "山西", "TJ": "天津", "ZJ": "浙江",
}


def read_rows() -> tuple[list[dict[str, str]], int]:
    with DATA.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    valid: list[dict[str, str]] = []
    for row in rows:
        candidate = row["candidate_id"]
        match = re.fullmatch(r"([A-Z]{2})-\d{4}", candidate)
        if match and match.group(1) in PROVINCES:
            row["province_code"] = match.group(1)
            row["province"] = PROVINCES[match.group(1)]
            valid.append(row)
    return valid, len(rows) - len(valid)


def write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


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
    fig.text(0.055, 0.94, "NOIP 2026  /  省级聚合", color="#356BA6", fontsize=12, weight="bold")
    fig.text(0.055, 0.885, title, fontsize=24, weight="bold", color="#24323A")
    fig.text(0.055, 0.835, subtitle, fontsize=10.5, color="#5E6B72")


def finish(fig: plt.Figure, number: int, caption: str) -> None:
    fig.text(0.055, 0.045, caption, fontsize=8.2, color="#7A858B")
    fig.savefig(FIGURES / f"noip2026-{number}.png")
    fig.savefig(FIGURES / f"noip2026-{number}.svg")
    plt.close(fig)


def caption(number: int, title: str, body: str) -> None:
    (CAPTIONS / f"noip2026-{number}.md").write_text(f"# 图 {number} {title}\n\n{body}\n", encoding="utf-8")


def main() -> None:
    setup()
    rows, excluded_n = read_rows()
    grouped: dict[str, list[dict[str, str]]] = {code: [] for code in PROVINCES}
    for row in rows:
        grouped[row["province_code"]].append(row)
    ordered = sorted(grouped, key=lambda code: np.median([float(r["total"]) for r in grouped[code]]), reverse=True)

    summary: list[dict[str, object]] = []
    for code in ordered:
        province_rows = grouped[code]
        totals = np.array([float(r["total"]) for r in province_rows])
        item_means = {field: float(np.mean([float(r[field]) for r in province_rows])) for field, _, _, _ in TASKS}
        summary.append({
            "province_code": code, "province": PROVINCES[code], "n": len(province_rows),
            "mean_total": float(np.mean(totals)), "median_total": float(np.median(totals)),
            "p25_total": float(np.percentile(totals, 25)), "p75_total": float(np.percentile(totals, 75)),
            "ge200_n": int(np.sum(totals >= 200)), "ge200_share": float(np.mean(totals >= 200)),
            **{f"mean_{field}": value for field, value in item_means.items()},
            **{f"rate_{field}": value / maximum for (field, _, _, maximum), value in zip(TASKS, item_means.values())},
        })
    write_csv(OUT / "noip2026-8-province-summary.csv", summary)
    write_csv(OUT / "noip2026-province-data-audit.csv", [
        {"metric": "ranking_input_rows", "value": len(rows) + excluded_n},
        {"metric": "excluded_anomalous_candidate_ids", "value": excluded_n},
        {"metric": "included_rows", "value": len(rows)},
        {"metric": "included_provinces", "value": len(ordered)},
    ])

    # Figure 8: distribution by province.
    fig = plt.figure(figsize=(13, 6.6), dpi=180)
    header(fig, "各省总分分布", f"有效排名记录 n={len(rows):,}，按省内中位数从高到低排列")
    ax = fig.add_axes([0.12, 0.16, 0.81, 0.63])
    display_order = ordered[::-1]
    values = [[float(r["total"]) for r in grouped[code]] for code in display_order]
    box = ax.boxplot(values, orientation="horizontal", patch_artist=True, showfliers=False, widths=0.62, medianprops={"color": "#E07A3F", "linewidth": 2})
    for patch in box["boxes"]:
        patch.set_facecolor("#9BB8D2")
        patch.set_edgecolor("#356BA6")
        patch.set_alpha(0.72)
    ax.set_yticks(range(1, len(display_order) + 1), [PROVINCES[c] for c in display_order])
    ax.set_xlim(0, 410)
    ax.set_xticks(np.arange(0, 341, 40))
    ax.set_xlabel("NOIP 2026 总分")
    ax.grid(axis="x", color="#DDE3E8", linewidth=0.65)
    ax.set_axisbelow(True)
    for index, item in enumerate(summary[::-1], start=1):
        ax.text(
            342,
            index,
            f"n={item['n']}, P50={item['median_total']:.0f}, P75={item['p75_total']:.0f}",
            va="center",
            fontsize=7.2,
            color="#7A858B",
        )
    finish(fig, 8, "数据口径：按准考证号前缀归并省份，剔除异常代码 AH0082；箱体为四分位区间，橙线为中位数。仅展示 20 省聚合结果。")
    caption(8, "各省总分分布", "箱线图按省内总分中位数排序。分母为清洗后的 ranking.csv 记录，异常省份代码 AH0082 未纳入省级比较。")

    # Figure 9: high-score share.
    ge200 = sorted(
        [{"province_code": item["province_code"], "province": item["province"], "n": item["n"], "ge200_n": item["ge200_n"], "ge200_share": item["ge200_share"]} for item in summary],
        key=lambda item: item["ge200_share"],
        reverse=True,
    )
    write_csv(OUT / "noip2026-9-province-ge200.csv", ge200)
    fig = plt.figure(figsize=(13, 6.6), dpi=180)
    header(fig, "各省达到 200 分的比例", "统一使用总分 ≥200 分，柱顶同时标注人数与省内样本量")
    ax = fig.add_axes([0.10, 0.19, 0.84, 0.58])
    bars = ax.bar([item["province"] for item in ge200], [item["ge200_share"] * 100 for item in ge200], color="#356BA6", width=0.68)
    ax.set_ylim(0, max(item["ge200_share"] for item in ge200) * 100 * 1.25)
    ax.set_ylabel("占省内有效记录比例（%）")
    ax.tick_params(axis="x", rotation=45)
    ax.grid(axis="y", color="#DDE3E8", linewidth=0.65)
    ax.set_axisbelow(True)
    for bar, item in zip(bars, ge200):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.3, f"{item['ge200_n']}/{item['n']}\n{item['ge200_share'] * 100:.1f}%", ha="center", va="bottom", fontsize=7)
    finish(fig, 9, "数据口径：分子为该省总分 ≥200 的记录数，分母为该省清洗后有效排名记录数；这是本批观测样本的描述性比例，不是全国参赛比例。")
    caption(9, "各省达到 200 分的比例", "各省使用同一 200 分阈值。柱顶给出分子/分母和百分比，未将异常代码 AH0082 归入任何省份。")

    # Figure 10: item score-rate heatmap.
    rate_rows = []
    matrix = []
    for item in summary:
        rate_rows.append({"province_code": item["province_code"], "province": item["province"], **{field: item[f"rate_{field}"] for field, _, _, _ in TASKS}})
        matrix.append([item[f"rate_{field}"] * 100 for field, _, _, _ in TASKS])
    write_csv(OUT / "noip2026-10-province-item-rates.csv", rate_rows)
    fig = plt.figure(figsize=(13, 6.6), dpi=180)
    header(fig, "各省四题得分率", "每个单元格为该省该题平均得分率，题目满分差异已归一化")
    ax = fig.add_axes([0.18, 0.17, 0.72, 0.64])
    image = ax.imshow(np.array(matrix), cmap="YlGnBu", vmin=0, vmax=100, aspect="auto")
    ax.set_xticks(range(4), [label for _, label, _, _ in TASKS])
    ax.set_yticks(range(len(ordered)), [PROVINCES[c] for c in ordered])
    for i, row in enumerate(matrix):
        for j, value in enumerate(row):
            ax.text(j, i, f"{value:.1f}%", ha="center", va="center", fontsize=8, color="#FCFBF8" if value > 55 else "#24323A")
    colorbar = fig.colorbar(image, ax=ax, fraction=0.03, pad=0.03)
    colorbar.set_label("平均得分率（%）")
    finish(fig, 10, "数据口径：题目得分除以各自满分后计算省级平均值；颜色只编码得分率，不编码省份强弱标签。")
    caption(10, "各省四题得分率", "四题分别按 100、100、100、40 分满分归一化，再按省份求平均。该图不能单独解释题目因果或省份能力差异。")

    # Figure 11: overall item contribution without total-score bands.
    means = np.array([float(np.mean([float(r[field]) for r in rows])) for field, _, _, _ in TASKS])
    total_mean = float(np.mean([float(r["total"]) for r in rows]))
    contributions = means / total_mean * 100
    contribution_rows = [{"item": label, "field": field, "mean_score": mean, "share_of_mean_total": share} for (field, label, _, _), mean, share in zip(TASKS, means, contributions)]
    write_csv(OUT / "noip2026-11-item-contribution.csv", contribution_rows)
    fig = plt.figure(figsize=(13, 6.6), dpi=180)
    header(fig, "四题对平均总分的贡献", "不按总分分段，直接展示全体有效记录的题目平均得分及其占平均总分比例")
    ax = fig.add_axes([0.12, 0.22, 0.78, 0.48])
    bars = ax.bar([label for _, label, _, _ in TASKS], contributions, color=[color for _, _, color, _ in TASKS], width=0.58)
    ax.set_ylim(0, max(contributions) * 1.28)
    ax.set_ylabel("占平均总分比例（%）")
    ax.grid(axis="y", color="#DDE3E8", linewidth=0.65)
    ax.set_axisbelow(True)
    for bar, mean, share in zip(bars, means, contributions):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.5, f"{mean:.2f} 分\n{share:.1f}%", ha="center", va="bottom", fontsize=9)
    finish(fig, 11, "数据口径：全体清洗后有效记录 n=%d；贡献比例为题目平均得分除以平均总分，不按总分区间切分，也不表示题目独立因果贡献。" % len(rows))
    caption(11, "四题对平均总分的贡献", "图中不使用总分分段。每根柱同时给出该题平均得分和其占平均总分的比例，分母为清洗后有效记录。")
    print(f"rows={len(rows)} provinces={len(ordered)}")


if __name__ == "__main__":
    main()
