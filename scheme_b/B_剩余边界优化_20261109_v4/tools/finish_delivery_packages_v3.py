"""Finish delivery without assuming a system-wide PowerShell 7 installation.

Earlier packaging attempts and scientific evidence are retained unchanged.
The explicitly supplied, locally resolved PowerShell executable is used only
for the existing portable demonstration; no installation or policy changes.
"""
from pathlib import Path
import argparse
import datetime
import hashlib
import json
import os
import shutil
import subprocess
import zipfile

parser = argparse.ArgumentParser()
parser.add_argument("--powershell", required=True)
args = parser.parse_args()
root = Path(__file__).resolve().parents[1]
work = Path("E:/B_remaining_optimization_20261109_v4")
release = work / "release_closed_loop_C"
shell = Path(args.powershell).resolve(strict=True)


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(2**20), b""):
            h.update(block)
    return h.hexdigest()


def read_json(relative):
    return json.loads((root / relative).read_text(encoding="utf-8-sig"))


def files(folder):
    for current, dirs, names in os.walk(folder, followlinks=False):
        dirs[:] = sorted(d for d in dirs
                         if not Path(current, d).is_junction()
                         and not Path(current, d).is_symlink()
                         and d not in {"__pycache__", ".git", "cache", "cache_verified", "zig_cache"})
        for name in sorted(names):
            if not name.endswith((".lock", ".semaphore", ".pyc")):
                yield Path(current, name)


def run_demo(folder):
    result = subprocess.run([str(shell), "-NoProfile", "-File",
                             str(folder / "运行W001复现.ps1")],
                            capture_output=True, timeout=60)
    stdout = result.stdout.decode("utf-8", errors="replace")
    stderr = result.stderr.decode("utf-8", errors="replace")
    assert result.returncode == 0, (result.returncode, stdout, stderr)
    assert "VERIFIED peakNm=" in stdout, stdout
    return dict(actual_exit_code=result.returncode, stdout=stdout, stderr=stderr)


def zipped(path, entries):
    entries = list(entries)
    names = [name.replace("\\", "/") for _, name in entries]
    assert len(set(names)) == len(names), "Duplicate archive entry"
    assert not path.exists(), f"Refuse to overwrite {path}"
    partial = path.with_name(path.name + ".partial")
    assert not partial.exists(), f"Retain earlier partial: {partial}"
    with zipfile.ZipFile(partial, "x", compression=zipfile.ZIP_DEFLATED,
                         compresslevel=6, allowZip64=True) as archive:
        for (source, _), name in zip(entries, names):
            archive.write(source, name)
    with zipfile.ZipFile(partial) as archive:
        assert archive.testzip() is None
        assert archive.namelist() == names
    partial.rename(path)
    info = dict(path=str(path), bytes=path.stat().st_size,
                sha256=sha(path), entries=len(entries), CRC_verified=True)
    print(json.dumps(info, ensure_ascii=True), flush=True)
    return info


certificate = read_json("reports/C仿真生产后端_最终数值验收.json")
assert certificate["all96_C_process_exit_codes_zero"]
assert read_json("reports/original_frozen_evidence_preservation_final.json")["failures"] == []
assert read_json("evidence/original_frozen_evidence_final_process.json")["actual_exit_code"] == 0
assert read_json("evidence/csim_verified_full_96_process.json")["actual_exit_code"] == 0
assert not (root / "交付包校验_20261110.json").exists()
version = subprocess.run([str(shell), "-NoProfile", "-Command",
                          "$PSVersionTable.PSVersion.ToString()"],
                         capture_output=True, timeout=20)
assert version.returncode == 0
shell_version = version.stdout.decode("utf-8", errors="strict").strip()
assert int(shell_version.split(".")[0]) >= 7, shell_version
demo = run_demo(release)
demo.update(shell=str(shell), shell_version=shell_version,
            global_execution_policy_changed=False,
            earlier_PS5_and_hardcoded_path_failures_retained=True)
(root / "evidence/portable_closed_loop_demo_v3.json").write_text(
    json.dumps(demo, ensure_ascii=False, indent=2), encoding="utf-8")

# Document timing provenance without altering any frozen numeric MAT file.
provenance = release / "MATLAB数值与计时读取说明.md"
assert not provenance.exists()
provenance.write_text(
    "# 数值和计时的读取范围\n\n"
    "正式96任务信号位于方案目录 results/csim_numeric_v2。先 addpath('src') 并运行 setup_g1，"
    "再用 load_csim_signals('Q001') 读取。读取器将原始初步周期耗时保留为 "
    "unverified_original_timing_ms，并从 reports/csim_verified_timings.mat 载入经过校验和/"
    "编译屏障保护的正式计时。直接 load 数值 MAT 时，不能把旧耗时列当正式验收计时。\n\n"
    "本复现包程序每次都重新计算主信号，实时打印的耗时随本机负载变化；没有把旧耗时拷贝为新测试。"
    "源码、冻结输入及主信号核对与耗时验证是不同检查。\n\n"
    "不安装 PowerShell 时也可在命令提示符中执行：\n\n"
    "`b4_closed_loop_verified.exe demo\\W001_input.bin W001_new_output.bin`\n\n"
    "请选择尚不存在的新输出文件名。推荐使用 PowerShell 7 的现成脚本，它还会校验输入/"
    "程序 SHA-256 和独立冻结峰值。\n", encoding="utf-8")
portable = zipped(root / "完整C闭环仿真复现包_W001_20261110.zip",
                  ((p, str(p.relative_to(release))) for p in files(release)
                   if not p.name.startswith("W001_output_")))

# Test the actual unpacked artifact, not merely its staging directory.
unpacked = work / "delivery_unpack_QA_v3"
assert not unpacked.exists()
unpacked.mkdir()
with zipfile.ZipFile(portable["path"]) as archive:
    archive.extractall(unpacked)
unpacked_demo = run_demo(unpacked)
(root / "evidence/portable_unpacked_demo_v3.json").write_text(
    json.dumps(dict(**unpacked_demo, folder=str(unpacked),
                    archive_sha256=portable["sha256"], shell=str(shell)),
               ensure_ascii=False, indent=2), encoding="utf-8")

projects = []
for name in ["dq_map", "transient_v6_verified_current",
             "transient_v7_BE_refinement", "transient_v8_long_fine"]:
    folder = work / "em" / name
    assert folder.is_dir()
    projects.extend((p, str(p.relative_to(work / "em"))) for p in files(folder))
raw_project_bytes = sum(p.stat().st_size for p, _ in projects)
assert raw_project_bytes + 256 * 2**20 < shutil.disk_usage(root).free
projectzip = zipped(root / "条件Maxwell电机工程与最终旋转场_20261110.zip", projects)

entries = []
for name in ["src", "source_g0", "config", "native", "runtime", "csim", "thermal",
             "em", "tools", "tests", "reports", "logs", "evidence"]:
    entries.extend((p, str(p.relative_to(root))) for p in files(root / name))
entries.extend((p, p.name) for p in sorted(root.iterdir())
               if p.is_file() and p.suffix in {".md", ".json"})
sourcezip = zipped(root / "方案B剩余边界优化_源码配置与核验证据_20261110.zip", entries)
result = dict(status="DELIVERY_ARCHIVES_HASHED_AND_CRC_VERIFIED",
              utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
              archives=[portable, projectzip, sourcezip],
              raw_index="reports/原始数据与工程_SHA256索引.json",
              portable_demo_actual_exit=demo["actual_exit_code"],
              portable_unpacked_demo_actual_exit=unpacked_demo["actual_exit_code"],
              portable_demo_shell=str(shell), portable_demo_shell_version=shell_version,
              earlier_packaging_failures_retained=True,
              large_raw_not_duplicated_in_source_archive=True,
              original_evidence_final_readonly_hash_check="PASS")
(root / "交付包校验_20261110.json").write_text(
    json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
print("DELIVERY_COMPLETE", flush=True)
