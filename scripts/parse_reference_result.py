"""Parse LemonLime result.html into compact CSV summaries."""
from html import unescape
from pathlib import Path
import csv
import re
from collections import Counter, defaultdict

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'data/reference/private/reference_scores/result.html'
OUT = ROOT / 'reports/data/reference-scores-private'

def clean(fragment):
    fragment = re.sub(r'<[^>]*>', '', fragment)
    return unescape(fragment).replace('&nbsp;', ' ').strip()

def cells(row):
    return [clean(x) for x in re.findall(r'<td[^>]*>(.*?)</td>', row, re.S)]

def main():
    text = SRC.read_text(encoding='utf-8', errors='replace')
    OUT.mkdir(parents=True, exist_ok=True)
    first_end = text.find('</table>')
    ranking_html = text[:first_end]
    ranking = []
    for row in re.findall(r'<tr>(.*?)</tr>', ranking_html, re.S):
        c = cells(row)
        if len(c) >= 7 and c[0].isdigit():
            ranking.append({'rank': int(c[0]), 'candidate_id': c[1], 'total': float(c[2]),
                            'bird': float(c[3]), 'bomb': float(c[4]),
                            'brave': float(c[5]), 'chord': float(c[6])})
    # Detail blocks are bounded by contestant anchors. Each task has a summary score
    # and then a test-point table; extract both without retaining the 329 MB HTML.
    starts = list(re.finditer(r'<span class="d">\s*\u9009\u624b\uff1a([^<]+)</span>', text))
    task_rows = []
    point_counts = Counter()
    point_rows = []
    messages = []
    result_names = {
        '\u7b54\u6848\u6b63\u786e': 'AC', '\u7b54\u6848\u9519\u8bef': 'WA',
        '\u8d85\u8fc7\u65f6\u95f4\u9650\u5236': 'TLE', '\u8d85\u8fc7\u7a7a\u95f4\u9650\u5236': 'MLE',
        '\u7a0b\u5e8f\u4e0d\u80fd\u8fd0\u884c': 'CANNOT_RUN', '\u7a0b\u5e8f\u65e0\u6cd5\u8fd0\u884c': 'CANNOT_RUN', '\u4e0d\u53ef\u7528': 'CANNOT_RUN', '\u672a\u627e\u5230\u9009\u624b\u7a0b\u5e8f': 'MISSING',
        '\u8fd0\u884c\u65f6\u9519\u8bef': 'RE', '\u6587\u4ef6\u9519\u8bef': 'FILE_ERROR',
    }
    for i, m in enumerate(starts):
        cid = unescape(m.group(1).strip())
        end = starts[i+1].start() if i+1 < len(starts) else len(text)
        block = text[m.end():end]
        task_matches = list(re.finditer(r'<span>\s*\u8bd5\u9898\s+([^<]+)</span>', block))
        for j, tm in enumerate(task_matches):
            task = tm.group(1).strip()
            tend = task_matches[j+1].start() if j+1 < len(task_matches) else len(block)
            tb = block[tm.end():tend]
            if '\u672a\u627e\u5230\u9009\u624b\u7a0b\u5e8f' in tb:
                task_rows.append({'candidate_id': cid, 'task': task, 'score': 0, 'max_score': None, 'program': False, 'points': 0, 'AC': 0, 'WA': 0, 'TLE': 0, 'MLE': 0, 'RE': 0, 'CANNOT_RUN': 0, 'FILE_ERROR': 0, 'MISSING': 1})
                continue
            summary = re.search(r'<span class="c">([^<]+)</span>\s*/\s*([^<]+)', tb)
            score = float(summary.group(1)) if summary else 0
            maximum = float(summary.group(2)) if summary else None
            point_match = re.search(r'<tr><th>\u6d4b\u8bd5\u70b9</th>.*?</table>', tb, re.S)
            pblock = point_match.group(0) if point_match else ''
            counts = Counter()
            for prow in re.findall(r'<tr>(.*?)</tr>', pblock, re.S):
                pc = cells(prow)
                if len(pc) < 6 or not pc[0].startswith('#'):
                    continue
                raw = pc[2]
                status = 'OTHER'
                for label, code in result_names.items():
                    if label in raw:
                        status = code; break
                counts[status] += 1
                point_counts[status] += 1
                point_rows.append({'candidate_id': cid, 'task': task, 'point': pc[0].lstrip('#'), 'input': pc[1], 'status': status, 'raw_result': raw, 'time': pc[3], 'memory': pc[4], 'score': pc[5]})
                msg = re.search(r'data-message="([^"]*)"', prow, re.S)
                if msg:
                    message = unescape(msg.group(1))
                    messages.append({'candidate_id': cid, 'task': task, 'point': pc[0].lstrip('#'), 'status': status, 'watcher_message': 'Watcher' in message, 'message': message})
            task_rows.append({'candidate_id': cid, 'task': task, 'score': score, 'max_score': maximum, 'program': True, 'points': sum(counts.values()), **{k: counts[k] for k in ['AC','WA','TLE','MLE','RE','CANNOT_RUN','FILE_ERROR','MISSING']}})
    def write(name, rows):
        if not rows: return
        with (OUT/name).open('w', encoding='utf-8-sig', newline='') as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    write('ranking.csv', ranking)
    write('candidate_tasks.csv', task_rows)
    write('testpoints.csv', point_rows)
    write('judge_messages.csv', messages)
    by_task = defaultdict(Counter)
    for row in task_rows:
        by_task[row['task']]['tasks'] += 1
        by_task[row['task']]['programs'] += int(row['program'])
        for k in ['AC','WA','TLE','MLE','RE','CANNOT_RUN','FILE_ERROR','MISSING']:
            by_task[row['task']][k] += row[k]
    summary = {'source': str(SRC.relative_to(ROOT)), 'ranking_rows': len(ranking), 'contestant_blocks': len(starts), 'candidate_task_rows': len(task_rows), 'testpoint_rows': len(point_rows), 'message_rows': len(messages), 'watcher_message_rows': sum(x['watcher_message'] for x in messages), 'point_status_counts': dict(point_counts), 'task_summary': {k: dict(v) for k,v in by_task.items()}}
    (OUT/'summary.json').write_text(__import__('json').dumps(summary, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(__import__('json').dumps(summary, ensure_ascii=False, indent=2))

if __name__ == '__main__': main()
