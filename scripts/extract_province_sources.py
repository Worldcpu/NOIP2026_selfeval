"""Extract source files only, preserving archive paths; never compile or run them."""
from pathlib import Path
import csv
import hashlib
import json
import re
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / 'tools/7zip/full-x64/7z.exe'
DEST = ROOT / 'data/submissions/provinces'
OUT = ROOT / 'reports/audits/source_preparation'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    inventory = json.loads((ROOT/'reports/public/judging_budget/inventory.json').read_text(encoding='utf-8'))
    manifest_path=OUT/'extraction_manifest.json'
    previous=json.loads(manifest_path.read_text(encoding='utf-8')) if manifest_path.exists() else []
    previous_by={r['code']:r for r in previous}
    manifest = []
    for row in inventory['provinces']:
        archive = ROOT / row['archive']
        target = (DEST/row['code']).resolve()
        if not target.is_relative_to(ROOT.resolve()):
            raise RuntimeError('Destination outside workspace')
        previous_row=previous_by.get(row['code'])
        if previous_row and previous_row['success']:
            manifest.append(previous_row)
            print(row['code'],'previously extracted; preserved',flush=True)
            continue
        if target.exists() and any(target.iterdir()) and not previous_row:
            raise RuntimeError(f'Refusing to overwrite populated extraction: {target}')
        target.mkdir(parents=True, exist_ok=True)
        passwords = ['']
        for txt in archive.parent.glob('*.txt'):
            raw = txt.read_bytes()
            try:
                value = raw.decode('utf-8-sig').strip()
            except UnicodeDecodeError:
                value = raw.decode('gb18030').strip()
            if value:
                passwords.append(value)
                if re.match(r'^(?:解压)?密码\s*[:：]', value):
                    passwords.append(re.split('[:：]',value)[-1].strip())
        success = False
        start = time.monotonic()
        logs = []
        for password in dict.fromkeys(passwords):
            command = [str(TOOL),'x',str(archive),'-o'+str(target),'-y','-bd','-bb0','-sccUTF-8',
                       '-r','*.cpp','*.cc','*.cxx','*.c','*.pas']
            # Passwords with quotes/backslashes must not be passed through Windows command-line parsing.
            run = subprocess.run(command,input=((password+'\n')*3).encode('utf-8'),stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            output = (run.stdout+run.stderr).decode('utf-8','replace')
            for secret in passwords:
                if secret:
                    output=output.replace(secret,'[REDACTED]')
            logs.append({'returncode':run.returncode,'output':output})
            if run.returncode == 0:
                success = True
                break
        files = [p for p in target.rglob('*') if p.is_file()]
        item = {'province':row['province'],'code':row['code'],'archive':row['archive'],
                'archive_sha256':digest(archive),'success':success,'source_files':len(files),
                'seconds':round(time.monotonic()-start,2),'logs':logs}
        manifest.append(item)
        combined={r['code']:r for r in previous}
        combined.update({r['code']:r for r in manifest})
        manifest_path.write_text(json.dumps([combined[r['code']] for r in inventory['provinces'] if r['code'] in combined],ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print(row['code'], 'OK' if success else 'FAILED',len(files),'files',flush=True)
    programs = list(csv.DictReader((ROOT/'reports/public/judging_budget/program_budget.csv').open(encoding='utf-8-sig')))
    file_rows=[]
    for program in programs:
        path = DEST / program['code'] / program['source_path']
        file_rows.append({**program,'extracted_path':path.relative_to(ROOT).as_posix(),
                          'exists':path.is_file(),'sha256':digest(path) if path.is_file() else ''})
    with (OUT/'available_programs.csv').open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(file_rows[0]))
        writer.writeheader();writer.writerows(file_rows)
    result={'all_archives_extracted':all(r['success'] for r in manifest),
            'canonical_programs':len(file_rows),'canonical_programs_present':sum(r['exists'] for r in file_rows),
            'missing_programs':[{'code':r['code'],'candidate_id':r['candidate_id'],'source_path':r['source_path']} for r in file_rows if not r['exists']]}
    (OUT/'verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False),flush=True)


if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
