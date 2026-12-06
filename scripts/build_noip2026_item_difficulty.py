"""Build the first NOIP2026 chart from aggregate ranking data only."""
from pathlib import Path
import csv
import json
import os
import statistics

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault('MPLCONFIGDIR', str(ROOT / '.cache/matplotlib'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

SOURCE = ROOT / 'reports/data/reference-scores-private/ranking.csv'
OUT_DATA = ROOT / 'reports/data/noip2026_item_difficulty.csv'
OUT_FIG = ROOT / 'reports/public/figures/noip2026-1.png'

TASKS = [
    ('T1', 'chord', '普及', '#E07A3F', 100),
    ('T2', 'brave', '省选', '#7656A3', 100),
    ('T3', 'bird', 'NOI', '#3A506B', 100),
    ('T4', 'bomb', 'NOI+/CTSC', '#0B132B', 40),
]

DISPLAY_NAMES = {'T1': 'chord', 'T2': 'brave', 'T3': 'bird', 'T4': 'bomb'}


def main():
    with SOURCE.open(encoding='utf-8-sig', newline='') as stream:
        rows = list(csv.DictReader(stream))
    output = []
    for number, field, level, color, maximum in TASKS:
        values = [float(row[field]) for row in rows]
        output.append({
            'item': number, 'field': field, 'level': level, 'color': color,
            'max_score': maximum, 'n': len(values),
            'mean': sum(values) / len(values), 'median': statistics.median(values),
            'score_rate': sum(values) / (len(values) * maximum),
            'zero_rate': sum(x == 0 for x in values) / len(values),
            'full_rate': sum(x == maximum for x in values) / len(values),
            'watcher_policy': 'Watcher/CANNOT_RUN test point contributes 0; status retained separately',
        })
    OUT_DATA.parent.mkdir(parents=True, exist_ok=True)
    OUT_FIG.parent.mkdir(parents=True, exist_ok=True)
    with OUT_DATA.open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(output[0]))
        writer.writeheader()
        writer.writerows(output)

    plt.rcParams.update({
        'font.family': 'Microsoft YaHei', 'font.size': 10,
        'axes.unicode_minus': False, 'text.color': '#24323A',
        'axes.labelcolor': '#5E6B72', 'xtick.color': '#5E6B72',
        'ytick.color': '#5E6B72', 'axes.spines.top': False,
        'axes.spines.right': False, 'figure.facecolor': '#FCFBF8',
        'axes.facecolor': '#FCFBF8', 'savefig.facecolor': '#FCFBF8',
    })
    labels = [f"{x['item']} {DISPLAY_NAMES[x['item']]}" for x in output]
    means = [x['mean'] for x in output]
    rates = [x['score_rate'] * 100 for x in output]
    colors = [x['color'] for x in output]
    fig = plt.figure(figsize=(13,6.6), dpi=180)
    axes = [fig.add_axes([.055, .23, .425, .45]), fig.add_axes([.52, .23, .425, .45])]
    for ax in axes:
        ax.grid(axis='y', color='#DDE3E8', linewidth=.8)
        ax.set_axisbelow(True)
        ax.tick_params(colors='#5E6B72')
    fig.text(.055, .94, 'NOIP 2026  /  图 1  /  得分结构', color='#356BA6', fontsize=12, weight='bold')
    fig.text(.055, .885, '四题得分率与原始分', fontsize=24, weight='bold', color='#24323A')
    fig.text(.055, .835, '按题目难度标签展示均分与得分率；Watcher 测试点按 0 分计入，同时保留异常状态。', fontsize=10.5, color='#5E6B72')
    fig.text(.055, .71, '四题原始均分（单位：分）', fontsize=13, weight='bold', color='#24323A')
    fig.text(.52, .71, '四题得分率（得分 ÷ 题目满分）', fontsize=13, weight='bold', color='#24323A')
    bars0 = axes[0].bar(labels, means, color=colors, width=.62)
    axes[0].set_ylim(0, 100)
    axes[0].set_ylabel('平均得分（分）')
    bars1 = axes[1].bar(labels, rates, color=colors, width=.62)
    axes[1].set_ylim(0, 100)
    axes[1].set_ylabel('得分率（%）')
    for axis, bars, values in [(axes[0], bars0, means), (axes[1], bars1, rates)]:
        for bar, value in zip(bars, values):
            axis.text(bar.get_x() + bar.get_width() / 2, value + 2, f'{value:.2f}',
                      ha='center', va='bottom', fontsize=8)
    fig.text(.055, .105, '数值标签保留两位小数；左图为原始分，右图消除各题满分差异后展示得分率。', fontsize=9, color='#5E6B72')
    fig.text(.055, .06, f'来源：LemonLime result.html；n={len(rows):,}。Watcher/CANNOT_RUN 测试点得分计为 0，状态单独保留。', fontsize=8.5, color='#7A858B')
    # Keep the full canvas so the title retains the same left margin as the CSPS2026 atlas.
    fig.savefig(OUT_FIG, facecolor=fig.get_facecolor())
    fig.savefig(OUT_FIG.with_suffix('.svg'), facecolor=fig.get_facecolor())
    print(json.dumps({'source': str(SOURCE.relative_to(ROOT)), 'figure': str(OUT_FIG.relative_to(ROOT)), 'rows': output}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
