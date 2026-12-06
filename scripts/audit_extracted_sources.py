"""Read-only archive/source audit. Writes reports, never runs contestant code."""
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from collections import Counter

from complete_archive_extraction import ROOT, OUT, TOOL, SOURCE, read_passwords, safe_path


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        while chunk := stream.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def read_csv(name):
    with (OUT/name).open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def main():
    initial = json.loads((OUT/'extraction_manifest.json').read_text(encoding='utf-8'))
    complete = json.loads((OUT/'full_extraction_manifest.json').read_text(encoding='utf-8'))
    full_by = {r['code']: r for r in complete}
    retry = '--retry-failed' in sys.argv
    saved = json.loads((OUT/'acceptance_audit.json').read_text(encoding='utf-8')) if retry else {}
    saved_by = {r['code']: r for r in saved.get('archives', [])}
    archives = []
    for row in initial:
        if retry and saved_by.get(row['code'], {}).get('archive_test_pass'):
            archives.append(saved_by[row['code']])
            continue
        path = ROOT/row['archive']
        # Test ALL stored members, including AES authentication and non-source files.
        passwords = read_passwords(path.parent)
        attempts = []
        for password in passwords + ['']:
            run = subprocess.run([str(TOOL), 't', str(path), '-bd', '-bb0', '-sccUTF-8'],
                                 input=((password+'\n')*3).encode('utf-8'),
                                 capture_output=True, timeout=600)
            attempts.append(run.returncode)
            if run.returncode == 0:
                break
        stored = full_by[row['code']]
        actual_files = sum(p.is_file() for p in (SOURCE/row['code']).rglob('*'))
        check = {'code': row['code'], 'archive_test_pass': run.returncode == 0,
                 'archive_sha256_matches_original': sha(path) == row['archive_sha256'],
                 'full_extraction_verified': stored['success'],
                 'expected_files': stored['archive_files'], 'actual_files': actual_files,
                 'file_count_matches': actual_files == stored['archive_files'],
                 'attempt_exit_codes': attempts}
        archives.append(check)
        print(row['code'], 'archive test', run.returncode, 'files', actual_files, '/', stored['archive_files'], flush=True)

    programs = read_csv('available_programs.csv')
    source_bad = []
    empty = []
    for row in programs:
        path = ROOT/row['extracted_path']
        if not path.is_file() or sha(path) != row['sha256']:
            source_bad.append(row['extracted_path'])
        elif path.stat().st_size == 0:
            empty.append(row['extracted_path'])

    copies = read_csv('sample_600_copied_programs.csv')
    selected = read_csv('sample_600_candidates.csv')
    contest = ROOT/'selfeval/contests/NOIP2026_selfeval'
    copied_bad = []
    layout_bad = []
    for row in copies:
        path = ROOT/row['destination']
        if not path.is_file() or sha(path) != row['sha256']:
            copied_bad.append(row['destination'])
        expected = Path('source')/row['candidate_id']/row['task']/(row['task']+'.cpp')
        if path.relative_to(contest) != expected:
            layout_bad.append(row['destination'])
    expected_candidates = {r['candidate_id'] for r in selected}
    actual_candidates = {p.name for p in (contest/'source').iterdir() if p.is_dir()}
    expected_paths = {r['destination'] for r in copies}
    actual_paths = {p.relative_to(ROOT).as_posix() for p in (contest/'source').rglob('*') if p.is_file()}
    additional_files = sorted(actual_paths-expected_paths)
    missing_password = json.loads((OUT/'missing_password_archives.json').read_text(encoding='utf-8'))
    sample = {'expected_candidates': len(expected_candidates), 'actual_candidate_directories':len(actual_candidates),
              'missing_candidates':sorted(expected_candidates-actual_candidates),
              'additional_candidates':sorted(actual_candidates-expected_candidates),
              'expected_programs':len(copies), 'copied_hash_mismatches':copied_bad,
              'layout_errors':layout_bad, 'additional_files':additional_files,
              'strata':dict(Counter(r['stratum'] for r in selected))}
    checks = {'20_selected_archives_integrity_pass':all(r['archive_test_pass'] for r in archives),
              'selected_archives_unchanged':all(r['archive_sha256_matches_original'] for r in archives),
              'extraction_complete':all(r['full_extraction_verified'] and r['file_count_matches'] for r in archives),
              '33001_canonical_sources_unchanged':len(programs)==33001 and not source_bad,
              '600_sample_sources_unchanged':len(selected)==600 and len(copies)==1936 and not copied_bad,
              '600_sample_layout_valid':not layout_bad and not sample['missing_candidates']}
    result = {'checks':checks, 'all_checks_pass':all(checks.values()), 'archives':archives,
              'archive_files':sum(r['actual_files'] for r in archives),
              'canonical_programs':len(programs), 'canonical_hash_mismatches':source_bad,
              'empty_canonical_source_count':len(empty), 'empty_canonical_sources':empty,
              'sample':sample, 'missing_password':missing_password,
              'scope':'File integrity and layout only; no compilation, judging, or CDF modifications.'}
    (OUT/'acceptance_audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    lines = ['# 解压与源码验收', '', '日期：2026-12-05。仅检查文件完整性和目录，不编译或运行选手程序，不修改比赛配置。', '',
             '| 检查项 | 结果 |', '| --- | --- |']
    labels = ['20 省压缩包完整性（含密码与加密认证）','原压缩包 SHA-256','完整解压及文件数','33,001 份标准源码 SHA-256','600 人样本 1,936 份源码 SHA-256','600 人样本目录格式']
    lines += [f"| {label} | {'通过' if ok else '未通过'} |" for label,ok in zip(labels,checks.values())]
    lines += ['', f"完整归档共 {result['archive_files']:,} 个文件。`data/submissions/provinces/<省份>/` 保留原包结构，不能将省份目录直接当作 LemonLime 考生目录。比赛样本位于 `selfeval/contests/NOIP2026_selfeval/source/<考生号>/<题目>/<题目>.cpp`。", '',
              f"原包中空的标准源码有 {len(empty)} 份；保留原样，不代表解压损坏。", '',
              f"当前比赛 source 比原样本多 {len(sample['additional_candidates'])} 个考生目录、{len(additional_files)} 个文件，单列于 JSON，未删除或改动。", '',
              '缺少密码：云南 `YN-answers.zip`（395 文件）、甘肃 `GS-Senior.zip`（101 文件），尚未解压，不计入 20 省验收。', '',
              '通过文件验收不代表评测机或 Watcher 已通过稳定性验证，也不保证选手代码能够编译或得分。', '']
    (OUT/'acceptance_audit.md').write_text('\n'.join(lines),encoding='utf-8')
    print(json.dumps({'checks':checks,'archive_files':result['archive_files'],'empty_sources':len(empty),'sample':sample},ensure_ascii=False),flush=True)
    return 0 if result['all_checks_pass'] else 1


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    sys.exit(main())
