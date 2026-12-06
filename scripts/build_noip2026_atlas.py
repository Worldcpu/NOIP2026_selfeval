"""Build NOIP2026 charts 14-19."""
from pathlib import Path
import csv
import os
import statistics
from collections import Counter
os.environ.setdefault("MPLCONFIGDIR", str(Path(__file__).resolve().parents[1] / ".cache/matplotlib"))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "reports/data/reference-scores-private"
FIG = ROOT / "reports/public/figures"
OUT = ROOT / "reports/data"
CAP = ROOT / "reports/public/captions"
FIG.mkdir(parents=True, exist_ok=True)
OUT.mkdir(parents=True, exist_ok=True)
CAP.mkdir(parents=True, exist_ok=True)
TASKS = [("T1","chord","普及","#E07A3F",100),("T2","brave","省选","#7656A3",100),("T3","bird","NOI","#3A506B",100),("T4","bomb","NOI+/CTSC","#0B132B",40)]
DISPLAY_NAMES = {"T1":"chord", "T2":"brave", "T3":"bird", "T4":"bomb"}
plt.rcParams.update({"font.family":"Microsoft YaHei","font.size":10,"axes.unicode_minus":False,"text.color":"#24323A","axes.labelcolor":"#5E6B72","xtick.color":"#5E6B72","ytick.color":"#5E6B72","axes.spines.top":False,"axes.spines.right":False,"figure.facecolor":"#FCFBF8","axes.facecolor":"#FCFBF8","savefig.facecolor":"#FCFBF8"})

def read(name):
    with (DATA/name).open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f))
def canvas(k,title,subtitle):
    fig=plt.figure(figsize=(13,6.6),dpi=180)
    fig.text(.055,.94,f"NOIP 2026  /  图 {k}",color="#356BA6",fontsize=12,weight="bold")
    fig.text(.055,.885,title,fontsize=24,weight="bold",color="#24323A")
    fig.text(.055,.835,subtitle,fontsize=10.5,color="#5E6B72")
    return fig
def finish(fig,k,caption):
    fig.text(.055,.055,caption,fontsize=8.5,color="#7A858B")
    fig.savefig(FIG/f"noip2026-{k}.png")
    fig.savefig(FIG/f"noip2026-{k}.svg")
    plt.close(fig)
def csv_write(name,rows):
    with (OUT/name).open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def caption(k,title,text):
    (CAP/f"noip2026-{k}.md").write_text(f"# 图 {k} {title}\n\n{text}\n",encoding="utf-8")

ranking=read("ranking.csv")
points=read("testpoints.csv")
# 原图14，公开编号图2
fig=canvas(2,"四题得分分布","四题纵向排列，分别使用本题完整分值范围；柱上标注题分和人数占比。")
fig.set_size_inches(13, 9)
dist_rows=[]
for i,(num,field,level,color,mx) in enumerate(TASKS):
    vals=np.array([float(r[field]) for r in ranking]); counts=Counter(vals)
    xs=sorted(counts); ys=[counts[x]/len(vals)*100 for x in xs]
    y0 = .63 - i * .145
    ax=fig.add_axes([.17,y0,.775,.105])
    ax.bar(xs,ys,color=color,width=.72)
    ax.set_xlim(-mx*.02,mx*1.02);ax.set_ylim(0,max(ys)*1.52)
    for score,share in zip(xs,ys):
        ax.text(score,share+max(ys)*.025,f"{score:g}分 {share:.2f}%",ha="center",va="bottom",fontsize=5.5,rotation=90)
    ax.text(-.075,.5,f"{num} {DISPLAY_NAMES[num]}  ·  均分 {vals.mean():.2f}",transform=ax.transAxes,ha="right",va="center",weight="bold",color=color,fontsize=9)
    ax.set_yticks([0,max(ys)])
    ax.set_yticklabels(["0",f"{max(ys):.0f}%"],fontsize=7)
    ax.set_xticks(np.linspace(0,mx,min(6,mx+1),dtype=int))
    ax.set_xlabel("题分（分）",fontsize=7,labelpad=1)
    ax.grid(axis="y",color="#DDE3E8",linewidth=.6);ax.set_axisbelow(True)
    dist_rows += [{"item":num,"field":field,"score":x,"n":counts[x],"share":counts[x]/len(vals)} for x in xs]
finish(fig,2,"来源：LemonLime ranking.csv；每题 n=9,853，Watcher 测试点得分按 0 分计入。")
csv_write("noip2026-2-item-distribution.csv",dist_rows)
caption(2,"四题得分分布","四题各占一行，每题按自身满分设定横轴范围。每根柱同时标注题分和占全部该题记录的比例。")
# 15 total distribution and ECDF
tot=np.array([float(r["total"]) for r in ranking]); counts=Counter(tot); xs=sorted(counts)
fig=canvas(3,"总分分布与累计比例","总分按 10 分一档，右图查看达到各分数的累计人数比例。")
bins=np.arange(0,401,10); hist,_=np.histogram(tot,bins=np.arange(-.5,400.5,10)); labels=[f"{i}–{i+9}" for i in range(0,400,10)]
ax=fig.add_axes([.055,.24,.405,.48]);ax.bar(np.arange(40)*10+4.5,hist/len(tot)*100,color="#4F60A3",width=8);ax.set_xlim(0,400);ax.set_xticks(np.arange(0,401,50));ax.set_xlabel("总分（每 10 分一档）");ax.set_ylabel("占比（%）");ax.grid(axis="y",color="#DDE3E8");ax.set_axisbelow(True)
ax=fig.add_axes([.54,.24,.405,.48]);sx=np.sort(tot);ec=np.arange(1,len(sx)+1)/len(sx)*100;ax.plot(sx,ec,color="#356BA6",linewidth=2.2);ax.set_xlim(0,400);ax.set_ylim(0,100);ax.set_xlabel("总分（分）");ax.set_ylabel("累计比例（%）");ax.grid(color="#DDE3E8");ax.set_axisbelow(True)
finish(fig,3,"来源：LemonLime ranking.csv；左图固定按 10 分分箱，n=9,853，均值 110.49，中位数 112。")
csv_write("noip2026-3-total-distribution.csv",[{"band":labels[i],"lower":i*10,"upper":i*10+9,"n":int(hist[i]),"share":float(hist[i]/len(tot))} for i in range(40)])
caption(3,"总分分布与累计比例","左图固定使用 10 分分箱，右图保留逐分数 ECDF。")
# 16 gradient
fig=canvas(4,"排除本题后的得分梯度","每个面板按其余三题得分分段，避免用包含目标题的总分直接解释题目区分。"); grad=[]
for i,(num,field,level,color,mx) in enumerate(TASKS):
    vals=np.array([float(r[field]) for r in ranking]);ref=np.array([sum(float(r[f]) for _,f,_,_,_ in TASKS if f!=field) for r in ranking]);bounds=[(0,99),(100,199),(200,300)];means=[]
    for lo,hi in bounds:
        m=(ref>=lo)&(ref<=hi);mean=float(vals[m].mean()) if m.any() else 0;means.append(mean);grad.append({"item":num,"field":field,"reference_band":f"{lo}-{hi}","n":int(m.sum()),"mean":mean,"score_rate":mean/mx})
    ax=fig.add_axes([.055+(i%2)*.47,.49-(i//2)*.35,.38,.24]);ax.plot(["0–99","100–199","200–300"],means,color=color,marker="o",linewidth=2.3);ax.set_ylim(0,mx*1.12);ax.set_title(f"{num} {DISPLAY_NAMES[num]}",loc="left",weight="bold",color=color);ax.set_ylabel("平均分（分）");ax.grid(axis="y",color="#DDE3E8");ax.set_axisbelow(True)
    for j,value in enumerate(means): ax.text(j,value+mx*.035,f"{value:.2f}",ha="center",va="bottom",fontsize=8)
finish(fig,4,"来源：LemonLime ranking.csv；分组变量为其余三题总分，分母含全部观测记录。")
csv_write("noip2026-4-gradient.csv",grad);caption(4,"排除本题后的得分梯度","每个圆点标注该参考分组的题目均分。")
# 17 statuses
status_order=["AC","WA","TLE","RE","MLE","FILE_ERROR","CANNOT_RUN"]; status_colors=["#2F8F6B","#D05A5A","#C58B2A","#7656A3","#3A506B","#8C969D","#0B132B"];status_rows=[]
for num,field,level,_,_ in TASKS:
    sub=[p for p in points if p["task"]==field];c=Counter(p["status"] for p in sub)
    status_rows += [{"item":num,"field":field,"status":s,"n":c[s],"share":c[s]/len(sub)} for s in status_order]
fig=canvas(5,"评测状态分布","Watcher/CANNOT_RUN 单独保留，普通 WA、TLE、RE、MLE 作为独立状态展示。");ax=fig.add_axes([.055,.24,.89,.48]);x=np.arange(4);bottom=np.zeros(4)
for s,color in zip(status_order,status_colors):
    vals=[next(r["share"] for r in status_rows if r["item"]==num and r["status"]==s)*100 for num,_,_,_,_ in TASKS];ax.bar(x,vals,bottom=bottom,color=color,label=s,width=.62);bottom+=vals
ax.set_xticks(x,[f"{n} {DISPLAY_NAMES[n]}" for n,_,l,_,_ in TASKS]);ax.set_ylim(0,100);ax.set_ylabel("测试点占比（%）");ax.grid(axis="y",color="#DDE3E8");ax.set_axisbelow(True)
fig.legend(*ax.get_legend_handles_labels(),ncol=4,frameon=False,loc="upper center",bbox_to_anchor=(.5,.16))
finish(fig,5,"来源：LemonLime testpoints.csv；每题状态按测试点计数，CANNOT_RUN 对应 Watcher 异常保留。")
csv_write("noip2026-5-status.csv",status_rows);caption(5,"评测状态分布","图例放在图表下方。状态统计单位为测试点。")
# 18 cross-year metrics
def alpha(values):
    x=np.asarray(values);return 4/3*(1-(x.var(axis=0,ddof=1).sum()/x.sum(axis=1).var(ddof=1)))
x=np.array([[float(r[f]) for _,f,_,_,_ in TASKS] for r in ranking]);sd=float(x.sum(axis=1).std(ddof=1));a=float(alpha(x));sem=sd*(1-a)**.5
cross=[{"exam":"CSPS2025","n":28802,"mean":"","sd":81.75,"alpha":.7238,"sem":42.96,"source":"NOIP2025分析.md / CSPS2026 historical summary"},{"exam":"NOIP2025","n":9553,"mean":"","sd":55.74,"alpha":.6498,"sem":32.99,"source":"NOIP2025分析.md"},{"exam":"NOIP2026","n":len(ranking),"mean":float(tot.mean()),"sd":sd,"alpha":a,"sem":sem,"source":"LemonLime ranking.csv"}]
fig=canvas(6,"CSPS2025、NOIP2025、NOIP2026 指标对比","SD 与 SEM 使用左轴，Cronbach α 使用右轴，跨年数据源和清洗方式保留在图注。");ax=fig.add_axes([.055,.24,.89,.48]);xx=np.arange(3);w=.28
for j,(key,label,color) in enumerate([("sd","SD","#356BA6"),("sem","SEM","#E07A3F")]):
    vals=[r[key] if r[key] != "" else 0 for r in cross];ax.bar(xx+(j-.5)*w,vals,width=w,color=color,label=label)
right=ax.twinx();alpha_vals=[r["alpha"] for r in cross];right.plot(xx,alpha_vals,color="#7656A3",marker="o",linewidth=2.4,label="Cronbach α");right.set_ylim(0,.8);right.set_ylabel("Cronbach α")
ax.set_xticks(xx,[f"{r['exam']}\nn={r['n']:,}" for r in cross]);ax.set_ylabel("SD / SEM");ax.grid(axis="y",color="#DDE3E8");ax.set_axisbelow(True);h1,l1=ax.get_legend_handles_labels();h2,l2=right.get_legend_handles_labels();ax.legend(h1+h2,l1+l2,frameon=False,ncol=3,loc="upper center",bbox_to_anchor=(.5,1.08))
finish(fig,6,"来源：NOIP2025分析.md、CSPS2026历史指标与 NOIP2026 当前排名表；指标定义未统一时不计算变化率。")
csv_write("noip2026-6-cross-year.csv",cross);caption(6,"三场考试指标对比","使用双纵轴，SD 与 SEM 为左轴，Cronbach α 为右轴。")
# 19 watcher concentration
watch=[p for p in points if p["status"]=="CANNOT_RUN"];watch_count=Counter(p["task"] for p in watch);rows19=[]
for num,field,level,color,mx in TASKS:
    denom=sum(1 for p in points if p["task"]==field);rows19.append({"item":num,"field":field,"watcher_points":watch_count[field],"watcher_share":watch_count[field]/denom})
fig=canvas(7,"Watcher 异常集中性","按题目展示 CANNOT_RUN 测试点比例，成绩得分仍按 0 分计入并保留异常标记。");ax=fig.add_axes([.055,.24,.89,.48]);vals=[r["watcher_share"]*100 for r in rows19];bars=ax.bar([f"{r['item']} {DISPLAY_NAMES[r['item']]}" for r in rows19],vals,color=[x[3] for x in TASKS],width=.6);ax.set_ylim(0,max(vals)*1.25);ax.set_ylabel("Watcher/CANNOT_RUN 占比（%）");ax.grid(axis="y",color="#DDE3E8");ax.set_axisbelow(True)
for b,v in zip(bars,vals):ax.text(b.get_x()+b.get_width()/2,v+.02,f"{v:.2f}%",ha="center",va="bottom")
finish(fig,7,"来源：LemonLime testpoints.csv；异常状态独立统计，不从正式成绩中删除。")
csv_write("noip2026-7-watcher.csv",rows19);caption(7,"Watcher 异常集中性","Watcher/CANNOT_RUN 只作为评测状态统计。图表内容保持原图 19。")
print({"figures": [f"noip2026-{k}.png" for k in range(1,8)], "n": len(ranking)})

