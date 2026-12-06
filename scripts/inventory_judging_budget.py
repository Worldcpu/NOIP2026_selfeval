"""Read archive directories and calculate full-test execution budgets; never run submissions.

Run with ../CSPS2026/.venv/Scripts/python.exe from this event directory.
Dependencies: py7zr for 7z directory metadata; Windows tar for RAR listings.
Encrypted ZIP/7z directory listings do not verify that source content can be decrypted.
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
import subprocess
import sys
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARCHIVES = ROOT / "data/raw/archives"
OUT = ROOT / "reports/public/judging_budget"
PROVINCES = [
    ("北京市", "BJ"), ("江苏省", "JS"), ("陕西省", "SN"), ("山东省", "SD"),
    ("黑龙江省", "HL"), ("山西省", "SX"), ("上海市", "SH"), ("四川省", "SC"),
    ("广东省", "GD"), ("河南省", "HA"), ("湖北省", "HB"), ("湖南省", "HN"),
    ("江西省", "JX"), ("辽宁省", "LN"), ("浙江省", "ZJ"), ("福建省", "FJ"),
    ("天津市", "TJ"), ("安徽省", "AH"), ("河北省", "HE"), ("贵州省", "GZ"),
]
SOURCE_SUFFIXES = {".cpp", ".cc", ".cxx", ".c", ".pas"}


def list_archive(path: Path):
    if path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path) as archive:
            entries = [{"path": info.filename, "bytes": info.file_size,
                        "encrypted": bool(info.flag_bits & 1), "directory": info.is_dir()}
                       for info in archive.infolist()]
        return entries, "zipfile"
    if path.suffix.lower() == ".7z":
        import py7zr
        with py7zr.SevenZipFile(path) as archive:
            encrypted = archive.needs_password()
            entries = [{"path": info.filename, "bytes": info.uncompressed,
                        "encrypted": encrypted, "directory": info.is_directory}
                       for info in archive.list()]
        return entries, "py7zr"
    process = subprocess.run(["tar", "-tf", str(path)], capture_output=True, timeout=60)
    if process.returncode:
        raise RuntimeError(process.stderr.decode("utf-8", "replace")[:400])
    entries = [{"path": line, "bytes": None, "encrypted": None,
                "directory": line.endswith("/")}
               for line in process.stdout.decode("utf-8", "replace").splitlines()]
    return entries, "tar-directory-only"


def write_csv(name, rows, fields):
    with (OUT / name).open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def write_report(standards, plans, totals):
    tasks = standards["tasks"]
    seconds = totals["execution_cpu_budget_seconds"]
    compile_seconds = totals["programs"] * 30
    lines = [
        "# NOIP 2026 自测标准与最坏运行预算", "",
        "日期：2026-12-04。已阅读18页题面PDF，规则以第1页为主，题目范围见第4、8、11—12、18页。", "",
        "题面：[NOIP 2026 真题.pdf](../../../data/raw/archives/NOIP%202026%20真题.pdf)；提取文本：[NOIP2026-extracted.txt](../../../problems/NOIP2026-extracted.txt)；结构化规则：[standards.json](../../../selfeval/config/standards.json)。", "",
        "## 题目与逐点标准", "",
        "| 题号 | 题目 | 文件前缀 | 每点时限 | 内存上限 | 测试点 | 每点分值 | 每份程序运行预算 |",
        "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for task in tasks:
        lines.append(f"| T{task['order']} | {task['name']} | `{task['id']}` | {task['time_limit_seconds']} 秒 | {task['memory_limit_mib']} MiB | {task['testcase_count']} | {task['points_per_testcase']} | {task['time_limit_seconds'] * task['testcase_count']} 秒 |")
    lines += [
        "| 合计 | 四题 | — | — | 单任务最高2048 MiB | 95 | 总分400 | **270秒＝4分30秒** |", "",
        "每个测试文件中的多组数据共用该测试点时限。95个点应独立运行、独立计分；为保留逐点路径，某点WA/TL后继续评测其余点。没有组内全过才给分的额外规则。", "",
        "PDF第1页另规定：", "",
        "- 仅列C++提交方式，编译参数为 `-O2 -std=c++14 -static`。PDF引用当前最新公布的NOI Linux；[NOI Linux 2.0官方发布页](https://www.noi.cn/gynoi/jsgz/2021-07-16/732450.shtml)列明GCC 9.3.0、G++ 9.3.0，据此将C++自测编译目标设为G++ 9.3.0。本机计划安装旧版，尚未验证安装。", 
        "- 程序使用同名文件输入输出，例如 `chord.in` / `chord.out`，源码为 `chord.cpp`，文件名均为英文小写。测试数据的`.ans`应作为比较答案，不能要求程序写`.ans`。",
        "- 正常退出码为0，`main`返回类型为`int`；源文件不得超过100 KiB（102400字节）。",
        "- 栈空间上限与本题内存上限一致。不能沿用Ubuntu默认的小栈限制，也不能只限制栈而漏掉总内存。",
        "- 全文比较，过滤行末空格及文末换行。普通token比较会放宽规则，直接逐字节比较又可能过严。",
        "- 禁止通过`#pragma`改变编译器参数、使用内联汇编等体系结构相关指令。源码标记应留待核查，不自动改写考生代码。",
        "- 附加样例仅提供Linux格式。正式评测采用最新公布的NOI Linux，285K、3.70GHz、关闭睿频和能效核，整机内存96GB。96GB不是每份程序可使用的内存。", "",
        "## 最坏耗时的含义", "",
        "对每份能成功编译、需要跑全点的单题程序，以 `测试点数 × 每点时限` 计算运行预算。不依靠读代码估计算法耗时：程序可以在全部测试点上超时，任何算法标签都不能排除这种情况。没有源码或编译失败的题目不会消耗全点运行预算。", "",
        "**本表是题面时限对应的单核计算预算，不是墙钟时间的严格上限。** PDF没有说明CPU计时实现、编译超时、墙钟看门狗、答案比较时限或输出大小上限。无限输出、睡眠、等待子进程等行为不能只靠CPU时限约束；完整批次的严格上限必须在评测器中另设这些限制。监控轮询和杀进程也会有超时余量。", "",
        "在采用CPU计时的评测器中，记编译上限为C秒、每点墙钟上限为W秒、比较上限为D秒，则单题严格调度预算应按 `C + 测试点数 × (W + D + 启动/清理上限)` 计算。每题编译一次，不要每个点重编译。C、W、D目前均非题面官方规则，配置前不能写成官方上限。", "",
        "## 20省目录清点与运行预算", "",
        "每省仅选一个源码包，优先已解密副本；读取ZIP/7z/RAR目录后，以考生直属的`题目/题目.cpp`去重。归档目录不是正式参赛名册，能列出目录也不证明加密内容已解密。安徽`AH0082`在清点中归一为`AH-0082`，未修改源包。", "",
        "| 省份 | 考生目录 | chord | brave | bird | bomb | 程序数 | 运行预算/核时 |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in plans:
        lines.append(f"| {row['province']} | {row.get('candidate_directories',0):,} | {row.get('chord',0):,} | {row.get('brave',0):,} | {row.get('bird',0):,} | {row.get('bomb',0):,} | {row.get('programs',0):,} | {row.get('execution_cpu_budget_seconds',0)/3600:.2f} |")
    lines += [
        f"| **合计** | **{totals['candidate_directories']:,}** | **{totals['chord']:,}** | **{totals['brave']:,}** | **{totals['bird']:,}** | **{totals['bomb']:,}** | **{totals['programs']:,}** | **{seconds/3600:.2f}** |", "",
        f"按当前标准路径计，共{totals['test_runs']:,}次测试运行。{totals['missing_source_slots']:,}个题目位置没有标准路径源码，不能仅凭目录就当作真实空白答卷，需核查错名文件。另有{totals['noncanonical_sources']:,}份非标准路径源码（含草稿、备份、错目录、错文件名等），未自动替换或计入正式程序。", "",
        "如果保守地把每个考生都预算为四题全有源码，则运行预算为 "
        f"`{totals['candidate_directories']:,} × 270秒 = {totals['all_four_slot_cpu_budget_seconds']:,}秒 = {totals['all_four_slot_cpu_budget_seconds']/3600:.2f}核时`。该较宽预算可覆盖每考生每题最多选一个版本的后续路径核查，不包括把所有备份重复评测。云南、甘肃不在用户本次指定的20省范围内，未计入。", "",
        "## 并发与额外开销", "",
        "下表仅将运行预算均分给P个稳定且等性能的独立工作槽，假设满载、没有资源争用；它既不是实测工期，也不是墙钟严格上限。WSL暴露的逻辑CPU数不等于可并发的物理性能核数。", "",
        "| 工作槽P | 当前源码运行预算/小时 | 每考生四题全有源码/小时 | 当前源码另加每题30秒编译/小时 |",
        "| ---: | ---: | ---: | ---: |",
    ]
    for workers in [1,2,4,6,8]:
        lines.append(f"| {workers} | {seconds/3600/workers:.2f} | {totals['all_four_slot_cpu_budget_seconds']/3600/workers:.2f} | {(seconds+compile_seconds)/3600/workers:.2f} |")
    lines += ["",
        f"30秒编译上限只是容量规划示例，全部{totals['programs']:,}份程序均吃满时增加{compile_seconds/3600:.2f}槽时；编译器未受单核约束时也不能直接称CPU核时。每测试点额外50毫秒的启动、比较、清理开销，串行累计约{totals['test_runs']*.05/3600:.2f}小时。重复测一次大体翻倍相关运行和比较成本。", "",
        "内存按并发中的单题上限求和，最坏均为bomb时为`P × 2048 MiB`，再加编译、评测器、系统和文件缓存。例如8个bomb工作槽仅程序额度就需16GiB；官方96GB整机内存不能当作本机容量。建议任务队列按内存额度准入，初期用一个槽验证后再增加并发。", "",
        "## 最后：WSL Ubuntu 24.04、265K、DDR5怎样限制性能", "",
        "本地环境按用户提供的信息记录：WSL Ubuntu 24.04、265K、DDR5。用户称I7-265K；具体CPU型号字符串、WSL版本/资源配额、宿主频率和可用内存尚未实测。本次WSL只读查询被系统访问控制拒绝，因此以下是执行建议，尚未修改宿主、WSL或BIOS设置。", "",
        "1. **先对齐软件。** 官方NOI Linux 2.0发布页列明基于Ubuntu 20.04.1，内核5.4.0-42-generic、64位，GCC/G++ 9.3.0。这是发布时规格，不是对2026实际评测机的现场检测。准备G++ 9.3.0后显式指定编译器实际路径，并核验`g++-9 -dumpfullversion -dumpversion`确为9.3.0；仅安装GCC 9或使用名为`g++-9`的命令不能保证补丁版本一致。使用原参数试编译并验证静态库完整。记录实际路径、完整版本、`uname`、`/etc/os-release`、`ldd --version`和完整编译命令。Ubuntu 24.04的系统库仍可能与NOI Linux不同；容器可以固定工具链和库，但仍共享WSL内核。",
        "2. **频率和能效核由Windows宿主管理。** 若要接近官方条件，在主板/宿主支持下关闭睿频与能效核，并核实性能核在负载下频率；仅把最大处理器状态设为99%不保证固定3.70GHz，设置`.wslconfig`的`processors`也只限制虚拟CPU数量。WSL内的`taskset`只能绑定虚拟CPU，不能证明任务落在宿主性能核。需要宿主拓扑与虚拟机进程的处理器限制配合，并实测验证。",
        "3. **相同频率不能推出相同性能。** 265K与285K的缓存、核配置以及DDR5容量、频率、时序和内存访问行为仍可能不同；不能按型号、核心数或主频比例直接换算题目时限。整体CPU配额/占空比限速会制造等待和调度抖动，不能当作等效固定频率。",
        "4. **先跑一个槽，固定整个运行条件。** 测试数据、源码、可执行文件和临时工作目录置于WSL的Linux文件系统，避免大量小文件通过`/mnt/h`读写；逐个独立目录运行，先预热，记录CPU时间、墙钟时间和峰值内存。保存每次的并发、CPU限制、工具链和数据哈希。用不同类型的正常程序和靠近时限的程序重复运行，关注分布与得分翻转。",
        "5. **有参考机器才能做性能标定。** 若能在官方相同设置的机器上运行相同程序和相同测试点，计算`参考机时间/本机时间`并观察不同工作负载、各题和重复运行的差异。比值足够稳定时才讨论换算，并保留原题时限结果和校准结果两套记录。缺少参考机时，先按原题时限自测并标注环境差异；任何临时倍率只可作敏感性分析，不能宣称复现官方性能。",
        "6. **最后才扩大并发。** 比较1、2、4等工作槽下同批程序的时间与得分是否变化；发生明显波动就降低并发。CPU时间计量不能消除缓存、内存带宽或宿主负载对程序实际执行时间的影响。", "",
        "首次自测还需设置每点CPU限制、独立墙钟看门狗、进程组清理、总内存和栈、输出/比较上限、编译上限。普通TL与评测器故障分开记录，保留原始逐点日志。", "",
        "## 可复核文件", "",
        "- [每份程序预算](program_budget.csv)：一行一个考生—题目，含包内路径、点数与运行预算。",
        "- [每名考生预算](candidate_budget.csv)、[每省预算](province_budget.csv)。",
        "- [所选与备用压缩包](archive_inventory.csv)、[非标准路径源码](noncanonical_sources.csv)。",
        "- [完整清点结果](inventory.json)。复现脚本：[inventory_judging_budget.py](../../scripts/inventory_judging_budget.py)。",
        "- 本次仅阅读PDF、数据包目录和源码包目录；没有解压运行考生程序，也没有验证所有省份解密成功。", "",
    ]
    (OUT / "README.md").write_text("\n".join(lines), encoding="utf-8")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    standards = json.loads((ROOT / "selfeval/config/standards.json").read_text(encoding="utf-8"))
    tasks = {task["id"]: task for task in standards["tasks"]}
    plans, programs, candidate_rows, archive_rows, alternatives = [], [], [], [], []
    for province, code in PROVINCES:
        packages = sorted((ARCHIVES / province).glob("*"))
        packages = [p for p in packages if p.suffix.lower() in {".zip", ".rar", ".7z"}]
        packages.sort(key=lambda p: ("已解密" not in p.name, p.suffix.lower() != ".zip", p.name))
        if not packages:
            plans.append({"province": province, "code": code, "status": "missing archive"})
            continue
        path, entries, backend = None, None, None
        for package in packages:
            try:
                listed, reader = list_archive(package)
                archive_rows.append({"province": province, "archive": package.relative_to(ROOT).as_posix(),
                                     "selected": path is None, "entries": len(listed), "backend": reader,
                                     "archive_bytes": package.stat().st_size, "listing_status": "ok"})
                if path is None:
                    path, entries, backend = package, listed, reader
            except Exception as exc:
                archive_rows.append({"province": province, "archive": package.relative_to(ROOT).as_posix(),
                                     "selected": False, "entries": None, "backend": None,
                                     "archive_bytes": package.stat().st_size,
                                     "listing_status": f"{type(exc).__name__}: {exc}"})
        if path is None:
            plans.append({"province": province, "code": code, "status": "listing failed"})
            continue
        candidate_ids, slots, unrecognized = set(), defaultdict(list), []
        extra_sources, oversized, metadata_skipped = 0, 0, 0
        candidate_pattern = re.compile(rf"^{code}[-_]?(\d+)$", re.I)
        nonstandard_candidate_directories = set()
        for entry in entries:
            parts = entry["path"].replace("\\", "/").split("/")
            if "__MACOSX" in parts or any(p.startswith("._") for p in parts):
                metadata_skipped += 1
                continue
            matches = [(index, p) for index, p in enumerate(parts) if candidate_pattern.fullmatch(p)]
            if not matches:
                if Path(parts[-1]).suffix.lower() in SOURCE_SUFFIXES:
                    unrecognized.append(entry["path"])
                continue
            candidate_index, candidate_part = matches[0]
            candidate_id = code + "-" + candidate_pattern.fullmatch(candidate_part).group(1)
            if candidate_part.upper() != candidate_id:
                nonstandard_candidate_directories.add(candidate_part)
            candidate_ids.add(candidate_id)
            if entry["directory"]:
                continue
            filename = parts[-1]
            if Path(filename).suffix.lower() not in SOURCE_SUFFIXES:
                continue
            stem = Path(filename).stem
            # Only the immediate candidate/task/task.cpp is a judging submission.
            # Nested old/, mycode/, other candidates' folders and scratch files need review.
            canonical = parts[candidate_index + 1:] == [stem, filename]
            if filename in {f"{task}.cpp" for task in tasks} and canonical:
                slots[candidate_id, stem].append(entry)
                oversized += entry["bytes"] is not None and entry["bytes"] > standards["source_size_limit_bytes"]
            else:
                extra_sources += 1
                alternatives.append({"province": province, "candidate_id": candidate_id,
                                     "archive": path.relative_to(ROOT).as_posix(), "path": entry["path"],
                                     "reason": "noncanonical source filename or directory; manual selection needed"})
        counts = Counter(task for _, task in slots)
        duplicate_slots = sum(len(items) > 1 for items in slots.values())
        cpu_seconds = sum(tasks[task]["testcase_count"] * tasks[task]["time_limit_seconds"]
                          for _, task in slots)
        test_runs = sum(tasks[task]["testcase_count"] for _, task in slots)
        encrypted = sum(any(e["encrypted"] is True for e in variants) for variants in slots.values())
        for (candidate_id, task), variants in sorted(slots.items()):
            spec = tasks[task]
            programs.append({"province": province, "code": code, "candidate_id": candidate_id,
                             "task": task, "source_variants": len(variants),
                             "archive": path.relative_to(ROOT).as_posix(),
                             "source_path": variants[0]["path"],
                             "source_bytes": variants[0]["bytes"],
                             "encrypted_metadata": variants[0]["encrypted"],
                             "testcases": spec["testcase_count"],
                             "time_limit_seconds": spec["time_limit_seconds"],
                             "execution_cpu_budget_seconds": spec["testcase_count"] * spec["time_limit_seconds"],
                             "decryption_verified": False,
                             "selection_note": "ambiguous: select source version before judging" if len(variants)>1 else "canonical path from archive metadata"})
        for candidate_id in sorted(candidate_ids):
            present = [task for task in tasks if (candidate_id, task) in slots]
            candidate_rows.append({"province": province, "candidate_id": candidate_id,
                                   **{f"{task}_present": task in present for task in tasks},
                                   "programs": len(present),
                                   "test_runs": sum(tasks[t]["testcase_count"] for t in present),
                                   "execution_cpu_budget_seconds": sum(tasks[t]["testcase_count"] * tasks[t]["time_limit_seconds"] for t in present),
                                   "all_four_slot_cpu_budget_seconds": 270})
        plans.append({"province": province, "code": code, "status": "directory inventory only",
                      "archive": path.relative_to(ROOT).as_posix(), "reader": backend,
                      "candidate_directories": len(candidate_ids), **{t: counts[t] for t in tasks},
                      "programs": len(slots), "test_runs": test_runs,
                      "execution_cpu_budget_seconds": cpu_seconds,
                      "execution_cpu_budget_hours": round(cpu_seconds / 3600, 4),
                      "all_four_slot_cpu_budget_seconds": len(candidate_ids) * 270,
                      "missing_source_slots": len(candidate_ids) * 4 - len(slots),
                      "duplicate_source_slots": duplicate_slots, "noncanonical_sources": extra_sources,
                      "oversized_source_entries": oversized, "encrypted_program_slots": encrypted,
                      "metadata_entries_skipped": metadata_skipped, "unrecognized_sources": unrecognized,
                      "nonstandard_candidate_directories": sorted(nonstandard_candidate_directories),
                      "decryption_verified": False})
    totals = {key: sum(row.get(key, 0) for row in plans) for key in [
        "candidate_directories", *tasks, "programs", "test_runs", "execution_cpu_budget_seconds",
        "all_four_slot_cpu_budget_seconds", "missing_source_slots", "duplicate_source_slots", "noncanonical_sources"]}
    assert totals["programs"] == sum(totals[task] for task in tasks) == len(programs)
    assert totals["test_runs"] == sum(p["testcases"] for p in programs)
    assert totals["execution_cpu_budget_seconds"] == sum(p["execution_cpu_budget_seconds"] for p in programs)
    assert totals["candidate_directories"] == len(candidate_rows)
    assert len({(p["province"],p["candidate_id"],p["task"]) for p in programs})==len(programs)
    pdf = ROOT / standards["source_pdf"]
    results = {"as_of": "2026-12-04", "scope": "user-selected 20 provinces",
               "basis": "archive directory metadata; not verified decryption, compilation, or execution",
               "source_pdf_sha256": hashlib.sha256(pdf.read_bytes()).hexdigest(),
               "standards": standards, "provinces": plans, "totals": totals,
               "unselected_provinces_present": sorted(p.name for p in ARCHIVES.iterdir()
                   if p.is_dir() and p.name not in {n for n,_ in PROVINCES} and p.name != "官方测试数据")}
    (OUT / "inventory.json").write_text(json.dumps(results,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    write_csv("province_budget.csv", plans, ["province","code","candidate_directories",*tasks,
              "programs","test_runs","execution_cpu_budget_seconds","execution_cpu_budget_hours",
              "all_four_slot_cpu_budget_seconds","missing_source_slots","duplicate_source_slots",
              "noncanonical_sources","oversized_source_entries","encrypted_program_slots","decryption_verified","archive"])
    write_csv("program_budget.csv", programs, list(programs[0]))
    write_csv("candidate_budget.csv", candidate_rows, list(candidate_rows[0]))
    write_csv("archive_inventory.csv", archive_rows, list(archive_rows[0]))
    if alternatives:
        write_csv("noncanonical_sources.csv",alternatives,list(alternatives[0]))
    write_report(standards, plans, totals)
    print(json.dumps({"totals":totals,"province_issues":[p for p in plans if p.get('status')!='directory inventory only'
          or p.get('duplicate_source_slots') or p.get('noncanonical_sources') or p.get('unrecognized_sources')]},ensure_ascii=False,indent=2))


if __name__ == "__main__":
    if hasattr(sys.stdout,"reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
