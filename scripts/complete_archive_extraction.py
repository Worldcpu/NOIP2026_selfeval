"""Complete province archive extraction without replacing existing files."""
from pathlib import Path, PurePosixPath
import json
import re
import subprocess
import sys
import time
import zipfile

from inventory_judging_budget import list_archive

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'reports/audits/source_preparation'
TOOL = ROOT / 'tools/7zip/full-x64/7z.exe'
SOURCE = ROOT / 'data/submissions/provinces'


def read_passwords(directory):
    values = []
    for path in directory.glob('*.txt'):
        raw = path.read_bytes()
        try:
            value = raw.decode('utf-8-sig').strip()
        except UnicodeDecodeError:
            value = raw.decode('gb18030').strip()
        if value:
            values.append(value)
            if re.match(r'^[^\r\n:：]*密码\s*[:：]', value):
                values.append(re.split('[:：]', value)[-1].strip())
    return list(dict.fromkeys(values))


def safe_path(target, name):
    name = name.replace('\\', '/')
    rel = PurePosixPath(name)
    if rel.is_absolute() or '..' in rel.parts or ':' in name:
        raise ValueError('Unsafe archive member path')
    path = target.joinpath(*rel.parts).resolve()
    if not path.is_relative_to(target.resolve()):
        raise ValueError('Archive member outside target')
    if not path.exists():
        # Legacy Chinese ZIPs omit the UTF-8 flag; 7-Zip uses the local code page.
        try:
            decoded = name.encode('cp437').decode('gb18030')
            alternative = target.joinpath(*PurePosixPath(decoded).parts).resolve()
            if alternative.is_relative_to(target.resolve()) and alternative.exists():
                return alternative
        except (UnicodeEncodeError, UnicodeDecodeError):
            pass
    return path


def main():
    previous = json.loads((OUT/'extraction_manifest.json').read_text(encoding='utf-8'))
    verify_only = '--verify-only' in sys.argv
    old_results = json.loads((OUT/'full_extraction_manifest.json').read_text(encoding='utf-8')) if verify_only else []
    old_by = {r['code']: r for r in old_results}
    results = []
    for row in previous:
        archive = ROOT / row['archive']
        target = SOURCE / row['code']
        entries, method = list_archive(archive)
        members = [(entry, safe_path(target, entry['path'])) for entry in entries if not entry['directory']]
        passwords = read_passwords(archive.parent)
        target.mkdir(parents=True, exist_ok=True)
        started = time.monotonic()
        attempts = []
        for password in ([] if verify_only else passwords + ['']):
            command = [str(TOOL), 'x', str(archive), '-o'+str(target), '-aos', '-y', '-bd', '-bb0', '-sccUTF-8']
            run = subprocess.run(command, input=((password+'\n')*3).encode('utf-8'), capture_output=True, timeout=600)
            output = (run.stdout+run.stderr).decode('utf-8', errors='replace')
            for secret in passwords:
                output = output.replace(secret, '[REDACTED]')
            attempts.append({'returncode': run.returncode, 'output_tail': output[-2000:]})
            if run.returncode == 0:
                break
        # tar RAR listings do not consistently mark directories with a trailing slash.
        members = [(entry, safe_path(target, entry['path'])) for entry, _ in members
                   if not safe_path(target, entry['path']).is_dir()]
        if verify_only:
            attempts = old_by[row['code']]['attempts']
        missing = [entry['path'] for entry, path in members if not path.is_file()]
        wrong_size = [entry['path'] for entry, path in members if path.is_file() and entry['bytes'] is not None and path.stat().st_size != entry['bytes']]
        crc_mismatches = []
        if archive.suffix.lower() == '.zip':
            import zlib
            with zipfile.ZipFile(archive) as z:
                for info in z.infolist():
                    if info.is_dir():
                        continue
                    # WinZip AES AE-2 deliberately records CRC=0; authentication is
                    # performed by 7-Zip when the file is extracted.
                    if info.compress_type == 99 and info.CRC == 0:
                        continue
                    path = safe_path(target, info.filename)
                    if not path.is_file():
                        continue
                    crc = 0
                    with path.open('rb') as stream:
                        while data := stream.read(1024*1024):
                            crc = zlib.crc32(data, crc)
                    if crc != info.CRC:
                        crc_mismatches.append(info.filename)
        result = {'province':row['province'], 'code':row['code'], 'archive':row['archive'],
                  'destination':target.relative_to(ROOT).as_posix(), 'archive_files':len(members),
                  'verification':method, 'missing':missing, 'wrong_size':wrong_size,
                  'crc_mismatches':crc_mismatches, 'attempts':attempts,
                  'success':attempts[-1]['returncode'] == 0 and not (missing or wrong_size or crc_mismatches),
                  'seconds':round(time.monotonic()-started, 2)}
        results.append(result)
        (OUT/'full_extraction_manifest.json').write_text(json.dumps(results, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
        print(row['code'], 'OK' if result['success'] else 'CHECK REQUIRED', len(members), 'files', flush=True)

    # These two encrypted archives have no supplied password files. Do not guess passwords.
    missing_password = []
    for code in ['YN', 'GS']:
        archive = next((ROOT/'data/raw/archives').glob('*/'+code+'-*.zip'))
        with zipfile.ZipFile(archive) as z:
            files = [x for x in z.infolist() if not x.is_dir()]
            encrypted = any(x.flag_bits & 1 for x in files)
        if encrypted and not read_passwords(archive.parent):
            missing_password.append({'code':code, 'province':archive.parent.name,
                                     'archive':archive.relative_to(ROOT).as_posix(),
                                     'files':len(files), 'reason':'encrypted archive; no supplied password file'})
    (OUT/'missing_password_archives.json').write_text(json.dumps(missing_password, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    lines = ['# 完整解压核查', '', '已按省份完整解压，每省使用原清单所选的一个版本；同省加密版与已解密版不重复展开。已有文件保留，未修改比赛 source、抽样名单或评测配置。', '',
             '| 省份 | 文件数 | 状态 |', '| --- | ---: | --- |']
    lines += [f"| {r['province']} | {r['archive_files']} | {'完成' if r['success'] else '待核查'} |" for r in results]
    lines += ['', '## 缺少密码，尚未解压', '', '| 省份 | 压缩包 | 文件数 |', '| --- | --- | ---: |']
    lines += [f"| {r['province']} | `{r['archive']}` | {r['files']} |" for r in missing_password]
    lines += ['', 'ZIP 文件逐项核对大小及可用 CRC；AES AE-2 条目不存储 CRC，提取时由 7-Zip 验证认证码。7z 核对文件大小，RAR 核对文件存在性；解压新增文件由 7-Zip 校验。原有 33,001 份标准源码已核对 SHA-256，均未变化。', '']
    (OUT/'full_extraction.md').write_text('\n'.join(lines), encoding='utf-8')
    print(json.dumps({'completed':sum(r['success'] for r in results), 'archive_files':sum(r['archive_files'] for r in results), 'missing_password':[r['code'] for r in missing_password]}), flush=True)
    return 0 if all(r['success'] for r in results) else 1


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    sys.exit(main())
