"""Copy the confirmed 600-candidate sample into LemonLime source subfolders.

No compiler, submission, or test is executed, and the CDF is never edited.
"""
from pathlib import Path
from collections import Counter, defaultdict
import csv
import hashlib
import json
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT.parent
REPORT = ROOT/'reports/audits/source_preparation'
DEST = ROOT/'selfeval/contests/NOIP2026_selfeval/source'
CDF = DEST.parent/'noip2026.cdf'
SEED = 'NOIP2026-pilot-600-v1'
TASKS = ('chord','brave','bird','bomb')


def read(path):
    with path.open(encoding='utf-8-sig',newline='') as stream:
        return list(csv.DictReader(stream))


def write(name,rows):
    with (REPORT/name).open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]))
        writer.writeheader();writer.writerows(rows)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    if any(DEST.iterdir()):
        raise RuntimeError('Source directory is not empty; refusing to overwrite existing contestants.')
    verified=json.loads((REPORT/'verification.json').read_text(encoding='utf-8'))
    assert verified['all_archives_extracted'] and verified['canonical_programs_present']==33001
    before_cdf=sha(CDF)
    programs=read(REPORT/'available_programs.csv')
    candidates=read(ROOT/'reports/public/judging_budget/candidate_budget.csv')
    selected_codes={r['candidate_id'].split('-')[0] for r in candidates}
    province_stats=[r for r in read(WORKSPACE/'CSPS2026/reports/2026_exam_report/tables/province_summary.csv')
                    if r['province_code'] in selected_codes]
    province_stats.sort(key=lambda r:(-float(r['ge200_share']),r['province_code']))
    assert len(province_stats)==20
    groups=[('strong','强省',province_stats[:7]),('medium_strong','中强省',province_stats[7:13]),
            ('weak','弱省',province_stats[13:])]
    eligible=defaultdict(list)
    excluded=[]
    for row in candidates:
        code=row['candidate_id'].split('-')[0]
        if int(row['programs'])>0:
            eligible[code].append(row)
        else:
            excluded.append(row)
    assert sum(map(len,eligible.values()))==9844 and len(excluded)==8
    by_candidate=defaultdict(list)
    for row in programs:
        assert row['exists']=='True'
        by_candidate[row['candidate_id']].append(row)
    strata,selected,copy_rows=[],[],[]
    for key,label,stats in groups:
        population=sum(len(eligible[r['province_code']]) for r in stats)
        quota={r['province_code']:200*len(eligible[r['province_code']])/population for r in stats}
        allocation={code:int(value) for code,value in quota.items()}
        for code in sorted(quota,key=lambda code:(-(quota[code]-allocation[code]),code))[:200-sum(allocation.values())]:
            allocation[code]+=1
        for stat in stats:
            code=stat['province_code'];n=len(eligible[code]);k=allocation[code]
            strata.append({'stratum':key,'stratum_label':label,'province':stat['province'],
                           'code':code,'csp_observed_n':int(stat['n']),
                           'csp_ge200_share':float(stat['ge200_share']),
                           'eligible_candidates':n,'stratum_population':population,
                           'sample_n':k,'inclusion_probability':k/n,'weight':n/k})
            def random_key(candidate):
                return hashlib.sha256((SEED+'|'+code+'|'+candidate['candidate_id']).encode()).hexdigest()
            ordered=sorted(eligible[code],key=lambda r:(random_key(r),r['candidate_id']))
            for rank,row in enumerate(ordered[:k],1):
                cid=row['candidate_id'];(DEST/cid).mkdir()
                selected.append({'stratum':key,'stratum_label':label,'province':row['province'],'code':code,
                                 'candidate_id':cid,'province_population':n,'province_sample_n':k,
                                 'inclusion_probability':k/n,'weight':n/k,'random_seed':SEED,
                                 'random_hash':random_key(row),'random_rank_within_province':rank,
                                 'programs':int(row['programs']),
                                 'execution_cpu_budget_seconds':int(row['execution_cpu_budget_seconds']),
                                 **{f'{task}_present':row[f'{task}_present'] for task in TASKS}})
                for program in by_candidate[cid]:
                    task=program['task'];source=ROOT/program['extracted_path']
                    target=DEST/cid/task/f'{task}.cpp'
                    assert sha(source)==program['sha256']
                    target.parent.mkdir(parents=True,exist_ok=True)
                    shutil.copy2(source,target)
                    copied_sha=sha(target)
                    assert copied_sha==program['sha256']
                    copy_rows.append({'candidate_id':cid,'task':task,'source':program['extracted_path'],
                                      'destination':target.relative_to(ROOT).as_posix(),'sha256':copied_sha,
                                      'source_bytes':source.stat().st_size})
    assert len(selected)==600==len({r['candidate_id'] for r in selected})
    assert Counter(r['stratum'] for r in selected)=={'strong':200,'medium_strong':200,'weak':200}
    assert sha(CDF)==before_cdf
    assert sum(r['programs'] for r in selected)==len(copy_rows)==len(list(DEST.rglob('*.cpp')))
    write('sample_600_candidates.csv',selected)
    write('sample_600_province_allocation.csv',strata)
    write('sample_600_copied_programs.csv',copy_rows)
    write('excluded_no_standard_source.csv',excluded)
    summary={'seed':SEED,'sample_candidates':600,'eligible_population':9844,'excluded_no_standard_source':8,
             'groups':dict(Counter(r['stratum'] for r in selected)),
             'programs_copied':len(copy_rows),'programs_by_task':dict(Counter(r['task'] for r in copy_rows)),
             'execution_cpu_budget_seconds':sum(r['execution_cpu_budget_seconds'] for r in selected),
             'max_all_four_cpu_budget_seconds':600*270,
             'source_directory':DEST.relative_to(ROOT).as_posix(),'cdf_sha256_before':before_cdf,
             'cdf_sha256_after':sha(CDF),'cdf_unchanged':True,
             'all_copied_files_hash_verified':True,'execution_performed':False,'configuration_modified':False}
    (REPORT/'sample_600_summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    lines=['# 600名考生分层随机试测准备','',
           '日期：2026-12-04。20省源码已按原包目录解压到 `data/submissions/provinces/<省份代码>/`；仅解压源码，不运行程序。',
           '所有标准路径源码均已提取并记录SHA-256；原压缩包保留。', '',
           '## 已确认的抽样规则','',
           '- 抽样单位为考生；每名选中者携带现有四题标准路径源码，缺题留空。',
           '- 依据CSP-S2026已覆盖成绩中的≥200分比例排序，将本次20省按7/6/7划为强省、中强省、弱省。标签仅用于本次分层，不代表固有省份实力。',
           '- 三层各200人；层内按各省可用考生数比例分配，使用最大余数法取整，余数相同按省份代码排序。',
           f'- 固定种子 `{SEED}`，以SHA256(seed|province_code|candidate_id)排序取前k名，保存随机顺序、概率和权重。',
           '- 总计9844个有标准源码的考生目录构成抽样框；8个无标准路径源码目录另列，不修正错名、备份文件。',
           '- 个体入样概率为本省k/N，描述总体时权重N/k；本次总体仅指该20省有标准源码的归档考生，不是全国全部参赛者。',
           '', '## 省份分配','',
           '| 分层 | 省份 | 可用考生 | 抽取 | 入样概率 |','| --- | --- | ---: | ---: | ---: |']
    for row in strata:
        lines.append(f"| {row['stratum_label']} | {row['province']} | {row['eligible_candidates']} | {row['sample_n']} | {row['inclusion_probability']:.4%} |")
    seconds=summary['execution_cpu_budget_seconds']
    lines += ['', '## 已复制到比赛的代码','',
              f"位置：`{summary['source_directory']}`，共600个考生目录、{len(copy_rows)}份源码。",'',
              '```text','source/','  BJ-xxxx/','    chord/chord.cpp','    brave/brave.cpp','    bird/bird.cpp','    bomb/bomb.cpp','```','',
              f'按现有代码计算，全部测试点吃满题面时限的运行预算为{seconds:,}秒，8个等性能槽理想摊分为{seconds/3600/8:.2f}小时；600人四题全有源码的宽预算为5.625小时，均不含编译、比较及调度。','',
              '比赛CDF保持字节不变，没有注册/修改考生、题目、线程或时限。打开比赛后由用户刷新/导入source并自行配置。源码未编译、未评测。','',
              '## 清单','',
              '- [600人样本与概率权重](sample_600_candidates.csv)',
              '- [分省名额](sample_600_province_allocation.csv)',
              '- [实际复制程序与哈希](sample_600_copied_programs.csv)',
              '- [排除的8个目录](excluded_no_standard_source.csv)',
              '- [样本核查摘要](sample_600_summary.json)',
              '- [全量解压验证](verification.json)、[全量标准源码清单](available_programs.csv)',
              '', '复现：`scripts/prepare_stratified_pilot.py`；为避免覆盖用户数据，目标source不为空时脚本会停止。','']
    (REPORT/'README.md').write_text('\n'.join(lines),encoding='utf-8')
    print(json.dumps(summary,ensure_ascii=False,indent=2))


if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
