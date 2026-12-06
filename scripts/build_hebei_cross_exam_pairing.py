"""Build the public Hebei CSP-S 2026 versus NOIP 2026 score comparison.

The two exams use different candidate-number namespaces.  Each score table is
therefore joined by its own candidate number first, then the two exams are
linked by the unique name in the Hebei roster and CSP-S award lists.
"""

from __future__ import annotations

import csv
import math
import os
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
import matplotlib

os.environ.setdefault("MPLCONFIGDIR", str(ROOT / ".cache" / "matplotlib"))
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from statsmodels.nonparametric.smoothers_lowess import lowess


NOIP_DATA = ROOT / "reports" / "data" / "reference-scores-private"
CSP_DATA = ROOT.parent / "CSPS2026" / "lib" / "2026" / "CSP2026" / "Data"
PUBLIC_DATA = ROOT / "reports" / "data"
PRIVATE_DATA = ROOT / "reports" / "data" / "private"
FIGURES = ROOT / "reports" / "public" / "figures"
CAPTIONS = ROOT / "reports" / "public" / "captions"


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        raise ValueError(f"cannot write empty table: {path}")
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def clean_name(value: str) -> str:
    return re.sub(r"\s+", "", value or "")


def parse_roster() -> list[dict[str, str]]:
    values = [
        line.strip()
        for line in (ROOT / "河北参赛名单.md").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    roster: list[dict[str, str]] = []
    index = 0
    while index < len(values):
        if re.fullmatch(r"HE-\d{4}", values[index]) and index + 4 < len(values):
            roster.append(
                {
                    "noip_candidate_id": values[index],
                    "name": values[index + 1],
                    "gender": values[index + 2],
                    "school": values[index + 3],
                    "grade": values[index + 4],
                }
            )
            index += 5
        else:
            index += 1
    return roster


def pearson(x: np.ndarray, y: np.ndarray) -> float:
    return float(np.corrcoef(x, y)[0, 1])


def rank_values(values: np.ndarray) -> np.ndarray:
    order = np.argsort(values, kind="stable")
    ranks = np.empty(len(values), dtype=float)
    ranks[order] = np.arange(1, len(values) + 1, dtype=float)
    for value in np.unique(values):
        positions = np.flatnonzero(values == value)
        ranks[positions] = (positions.size + 1) / 2 + np.min(ranks[positions]) - 1
    return ranks


def draw_figure(
    x: np.ndarray,
    y: np.ndarray,
    spearman: float,
    lowess_fraction: float,
    output_stem: str,
) -> None:
    smooth = lowess(y, x, frac=lowess_fraction, it=2, return_sorted=True)
    pearson_r = pearson(x, y)
    predictions = lowess(y, x, frac=lowess_fraction, it=2, return_sorted=False)
    residuals = y - predictions
    mad = float(np.median(np.abs(residuals - np.median(residuals))))
    local_mask = x >= 200
    local_n = int(local_mask.sum())
    local_rho = pearson(rank_values(x[local_mask]), rank_values(y[local_mask]))
    x_max = max(400, int(math.ceil(float(x.max()) / 40) * 40))
    y_max = max(280, int(math.ceil(float(y.max()) / 40) * 40))
    equality = np.linspace(0, min(x_max, y_max), 100)

    fig = plt.figure(figsize=(13, 6.6), dpi=180)
    fig.text(0.055, 0.94, "NOIP 2026  /  河北跨考试配对", color="#356BA6", fontsize=12, weight="bold")
    fig.text(0.055, 0.885, "CSP-S 2026 与 NOIP 2026 成绩对比", fontsize=24, weight="bold", color="#24323A")
    fig.text(0.055, 0.835, "河北名单中按同名连接的完整配对，点不编码奖项等级", fontsize=10.5, color="#5E6B72")
    ax = fig.add_axes([0.09, 0.19, 0.84, 0.58])
    ax.fill_between(
        smooth[:, 0],
        np.maximum(0, smooth[:, 1] - mad),
        np.minimum(y_max, smooth[:, 1] + mad),
        color="#E07A3F",
        alpha=0.10,
        linewidth=0,
        label=f"LOWESS ± MAD ({mad:.1f})",
    )
    ax.scatter(x, y, s=28, color="#356BA6", alpha=0.62, edgecolors="#FCFBF8", linewidths=0.45)
    ax.axvline(200, color="#B8C2C9", linestyle=(0, (3, 4)), linewidth=0.9, alpha=0.65, zorder=1)
    ax.plot(equality, equality, color="#9AA7AF", linestyle=(0, (4, 3)), linewidth=1.2, label="y = x")
    ax.plot(
        smooth[:, 0],
        smooth[:, 1],
        color="#E07A3F",
        linewidth=2.4,
        label=f"LOWESS (frac = {lowess_fraction:.2f})",
    )
    ax.set_xlim(0, x_max)
    ax.set_ylim(0, y_max)
    ax.set_xticks(np.arange(0, x_max + 1, 40))
    ax.set_yticks(np.arange(0, y_max + 1, 40))
    ax.set_xlabel("CSP-S 2026 总分")
    ax.set_ylabel("NOIP 2026 总分")
    ax.grid(color="#DDE3E8", linewidth=0.65)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, loc="upper left")
    ax.text(
        0.98,
        0.97,
        f"n = {len(x)}    Pearson r = {pearson_r:.3f}\nSpearman rho = {spearman:.3f}\nLOWESS residual MAD = {mad:.1f}",
        transform=ax.transAxes,
        ha="right",
        va="top",
        fontsize=10,
        color="#24323A",
    )
    ax.text(
        205,
        238,
        f"(CSP-S ≥ 200, n = {local_n}, ρ = {local_rho:.3f})\n局部相关系数",
        ha="left",
        va="top",
        fontsize=9,
        color="#5E6B72",
    )
    fig.text(
        0.055,
        0.035,
        "数据口径：CSP-S 取 CCF 官方获奖名单总分，NOIP 取 LemonLime 本地自测排名表；按规范化姓名匹配，两场成绩分别按各自准考证号连接。样本仅覆盖获奖名单中可匹配者，不代表全体参赛者。",
        fontsize=8.3,
        color="#7A858B",
    )
    FIGURES.mkdir(parents=True, exist_ok=True)
    CAPTIONS.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURES / f"{output_stem}.png")
    fig.savefig(FIGURES / f"{output_stem}.svg")
    plt.close(fig)
    (CAPTIONS / f"{output_stem}.md").write_text(
        f"# 河北 CSP-S 2026 与 NOIP 2026 成绩对比（LOWESS frac={lowess_fraction:.2f}）\n\n"
        f"图中展示 {len(x)} 个完整配对。河北参赛名单与 CSP-S 2026 获奖名单按规范化姓名唯一匹配，再分别使用两场考试的准考证号连接本场成绩。"
        "CSP-S 分数取 CCF 官方获奖名单总分，NOIP 分数取 LemonLime 本地自测排名表。横轴为 CSP-S 2026 总分，纵轴为 NOIP 2026 总分。"
        f"橙色曲线为 statsmodels LOWESS，frac={lowess_fraction:.2f}，it=2。MAD 为残差相对其自身中位数的中位绝对偏差，值为 {mad:.1f} 分。"
        "该样本仅覆盖获奖名单中能匹配并取得两场分数的考生，不能代表全体参赛者。未匹配和缺分记录保留在私有审计表中。\n",
        encoding="utf-8",
    )


def main() -> None:
    roster = parse_roster()
    noip_rows = {
        row["candidate_id"]: row
        for row in read_csv(NOIP_DATA / "ranking.csv")
        if row["candidate_id"].startswith("HE-")
    }

    csp_score_path = next(path for path in CSP_DATA.glob("*.csv") if "河北" in path.name)
    csp_scores = {row["用户"]: row for row in read_csv(csp_score_path)}

    awards_by_name: defaultdict[str, list[dict[str, str]]] = defaultdict(list)
    for award_path in (CSP_DATA / "awards_csv").glob("*.csv"):
        if "一级" in award_path.name:
            level = "一级"
        elif "二级" in award_path.name:
            level = "二级"
        elif "三级" in award_path.name:
            level = "三级"
        else:
            continue
        for row in read_csv(award_path):
            if row.get("省份") == "河北" and row.get("准考证号", "").startswith("HE-S"):
                row["award_level"] = level
                awards_by_name[clean_name(row.get("姓名", ""))].append(row)

    audit_rows: list[dict[str, object]] = []
    pairs: list[dict[str, object]] = []
    for roster_row in roster:
        name = clean_name(roster_row["name"])
        candidates = awards_by_name.get(name, [])
        audit: dict[str, object] = {
            **roster_row,
            "csp_candidate_id": "",
            "candidate_csp_ids": "",
            "csp_score": "",
            "csp_score_table_score": "",
            "noip_score": "",
            "csp_score_mismatch": "",
            "award_level": "",
            "match_status": "",
        }
        if len(candidates) == 0:
            audit["match_status"] = "no_csp_award_name"
        elif len(candidates) > 1:
            audit["candidate_csp_ids"] = "|".join(row["准考证号"] for row in candidates)
            audit["match_status"] = "ambiguous_csp_name"
        else:
            award = candidates[0]
            csp_id = award["准考证号"]
            audit.update(
                {
                    "csp_candidate_id": csp_id,
                    "csp_score": award["总分"],
                    "csp_score_table_score": csp_scores.get(csp_id, {}).get("总分数", ""),
                    "award_level": award["award_level"],
                }
            )
            if csp_id in csp_scores:
                audit["csp_score_mismatch"] = float(award["总分"]) != float(csp_scores[csp_id]["总分数"])
            if roster_row["noip_candidate_id"] not in noip_rows:
                audit["match_status"] = "matched_name_no_noip_score"
            elif csp_id not in csp_scores:
                audit["match_status"] = "matched_name_no_csp_score"
            else:
                audit["noip_score"] = noip_rows[roster_row["noip_candidate_id"]]["total"]
                audit["match_status"] = "complete_pair"
                pairs.append(
                    {
                        "pair_index": len(pairs) + 1,
                        "csp_total": float(award["总分"]),
                        "noip_total": float(noip_rows[roster_row["noip_candidate_id"]]["total"]),
                        "noip_rank": int(float(noip_rows[roster_row["noip_candidate_id"]]["rank"])),
                    }
                )
        audit_rows.append(audit)

    if not pairs:
        raise RuntimeError("no complete pairs found")

    x = np.array([row["csp_total"] for row in pairs], dtype=float)
    y = np.array([row["noip_total"] for row in pairs], dtype=float)
    spearman = pearson(rank_values(x), rank_values(y))
    lowess_fraction = 0.50
    lowess_iterations = 2
    smooth = lowess(y, x, frac=lowess_fraction, it=lowess_iterations, return_sorted=True)
    lowess_predictions = lowess(y, x, frac=lowess_fraction, it=lowess_iterations, return_sorted=False)
    lowess_residuals = y - lowess_predictions
    lowess_mad = float(np.median(np.abs(lowess_residuals - np.median(lowess_residuals))))
    local_mask = x >= 200
    local_n = int(local_mask.sum())
    local_rho = pearson(rank_values(x[local_mask]), rank_values(y[local_mask]))
    statuses = {
        status: sum(row["match_status"] == status for row in audit_rows)
        for status in (
            "complete_pair",
            "matched_name_no_noip_score",
            "matched_name_no_csp_score",
            "ambiguous_csp_name",
            "no_csp_award_name",
        )
    }
    summary = [
        {"metric": "roster_n", "value": len(roster)},
        {"metric": "unique_name_matches", "value": statuses["complete_pair"] + statuses["matched_name_no_noip_score"] + statuses["matched_name_no_csp_score"]},
        {"metric": "complete_pair_n", "value": len(pairs)},
        {"metric": "ambiguous_name_n", "value": statuses["ambiguous_csp_name"]},
        {"metric": "no_csp_award_name_n", "value": statuses["no_csp_award_name"]},
        {"metric": "matched_but_missing_noip_score_n", "value": statuses["matched_name_no_noip_score"]},
        {"metric": "csp_award_vs_score_table_mismatch_n", "value": sum(bool(row["csp_score_mismatch"]) for row in audit_rows)},
        {"metric": "csp_mean", "value": float(np.mean(x))},
        {"metric": "noip_mean", "value": float(np.mean(y))},
        {"metric": "pearson_r", "value": pearson(x, y)},
        {"metric": "spearman_rho", "value": spearman},
        {"metric": "lowess_frac", "value": lowess_fraction},
        {"metric": "lowess_robust_iterations", "value": lowess_iterations},
        {"metric": "lowess_residual_mad", "value": lowess_mad},
        {"metric": "local_csp_ge_200_n", "value": local_n},
        {"metric": "local_spearman_rho", "value": local_rho},
        {"metric": "csp_source", "value": "CCF 2026 CSP-S official award list total score"},
        {"metric": "noip_source", "value": "LemonLime local-evaluation ranking.csv"},
        {"metric": "matching_rule", "value": "same normalized name; each exam score joined by its own candidate ID"},
    ]
    write_csv(PUBLIC_DATA / "hebei-cross-exam-summary.csv", summary)
    write_csv(PRIVATE_DATA / "hebei-cross-exam-pairing-audit.csv", audit_rows)

    plt.rcParams.update(
        {
            "font.family": "Microsoft YaHei",
            "font.size": 10,
            "axes.unicode_minus": False,
            "text.color": "#24323A",
            "axes.labelcolor": "#5E6B72",
            "xtick.color": "#5E6B72",
            "ytick.color": "#5E6B72",
            "axes.spines.top": False,
            "axes.spines.right": False,
            "figure.facecolor": "#FCFBF8",
            "axes.facecolor": "#FCFBF8",
            "savefig.facecolor": "#FCFBF8",
        }
    )
    fig = plt.figure(figsize=(13, 6.6), dpi=180)
    fig.text(0.055, 0.94, "NOIP 2026  /  河北跨考试配对", color="#356BA6", fontsize=12, weight="bold")
    fig.text(0.055, 0.885, "CSP-S 2026 与 NOIP 2026 成绩对比", fontsize=24, weight="bold", color="#24323A")
    fig.text(0.055, 0.835, "河北名单中按同名连接的完整配对，点不编码奖项等级", fontsize=10.5, color="#5E6B72")
    ax = fig.add_axes([0.09, 0.19, 0.84, 0.58])
    x_max = max(400, int(math.ceil(float(x.max()) / 40) * 40))
    y_max = max(280, int(math.ceil(float(y.max()) / 40) * 40))
    ax.fill_between(
        smooth[:, 0],
        np.maximum(0, smooth[:, 1] - lowess_mad),
        np.minimum(y_max, smooth[:, 1] + lowess_mad),
        color="#E07A3F",
        alpha=0.10,
        linewidth=0,
        label=f"LOWESS ± MAD ({lowess_mad:.1f})",
    )
    ax.scatter(x, y, s=28, color="#356BA6", alpha=0.62, edgecolors="#FCFBF8", linewidths=0.45)
    ax.axvline(200, color="#B8C2C9", linestyle=(0, (3, 4)), linewidth=0.9, alpha=0.65, zorder=1)
    equality = np.linspace(0, min(x_max, y_max), 100)
    ax.plot(equality, equality, color="#9AA7AF", linestyle=(0, (4, 3)), linewidth=1.2, label="y = x")
    ax.plot(smooth[:, 0], smooth[:, 1], color="#E07A3F", linewidth=2.4, label="LOWESS (frac = 0.50)")
    ax.set_xlim(0, x_max)
    ax.set_ylim(0, y_max)
    ax.set_xticks(np.arange(0, x_max + 1, 40))
    ax.set_yticks(np.arange(0, y_max + 1, 40))
    ax.set_xlabel("CSP-S 2026 总分")
    ax.set_ylabel("NOIP 2026 总分")
    ax.grid(color="#DDE3E8", linewidth=0.65)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, loc="upper left")
    ax.text(
        0.98,
        0.97,
        f"n = {len(pairs)}    Pearson r = {pearson(x, y):.3f}\nSpearman rho = {spearman:.3f}\nLOWESS residual MAD = {lowess_mad:.1f}",
        transform=ax.transAxes,
        ha="right",
        va="top",
        fontsize=10,
        color="#24323A",
    )
    fig.text(
        0.055,
        0.045,
        "数据口径：CSP-S 取 CCF 官方获奖名单总分，NOIP 取 LemonLime 本地自测排名表；名单按规范化姓名唯一匹配，两场成绩分别按各自准考证号连接。该图仅覆盖获奖名单中可匹配者，不代表全体参赛者。",
        fontsize=8.3,
        color="#7A858B",
    )
    FIGURES.mkdir(parents=True, exist_ok=True)
    CAPTIONS.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURES / "noip2026-hebei-cross-exam-frac-050.png")
    fig.savefig(FIGURES / "noip2026-hebei-cross-exam-frac-050.svg")
    plt.close(fig)
    (CAPTIONS / "noip2026-hebei-cross-exam-frac-050.md").write_text(
        "# 河北 CSP-S 2026 与 NOIP 2026 成绩对比\n\n"
        f"图中展示 {len(pairs)} 个完整配对。河北参赛名单与 CSP-S 2026 获奖名单按规范化姓名唯一匹配，"
        "再分别使用两场考试的准考证号连接本场成绩。CSP-S 分数取 CCF 官方获奖名单总分，NOIP 分数取 LemonLime 本地自测排名表。横轴为 CSP-S 2026 总分，纵轴为 NOIP 2026 总分。"
        "图中不使用奖项等级编码，也不公开姓名、学校或准考证号。该样本仅覆盖获奖名单中能匹配并取得两场分数的考生，不能代表全体参赛者。未匹配和缺分记录保留在私有审计表中。\n",
        encoding="utf-8",
    )
    with (CAPTIONS / "noip2026-hebei-cross-exam-frac-050.md").open("a", encoding="utf-8") as caption_file:
        caption_file.write(
            f"\n橙色曲线使用 statsmodels LOWESS，frac=0.50、it=2。浅橙带表示曲线周围 ±MAD={lowess_mad:.1f} 分的残差参考带，不是置信区间。MAD 定义为 `median(|e - median(e)|)`，其中 e 为 NOIP 分数减去 LOWESS 拟合值。局部相关系数针对 CSP-S ≥ 200 的子样本，n={local_n}，Spearman ρ={local_rho:.3f}。\n"
        )
    print(f"complete_pairs={len(pairs)} roster={len(roster)}")


if __name__ == "__main__":
    main()
