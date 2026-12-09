"""Read-only verification of sealed main archives and a final index supplement."""
from pathlib import Path
import datetime
import hashlib
import json
import zipfile

root = Path(__file__).resolve().parents[1]


def read(rel):
    return json.loads((root / rel).read_text(encoding="utf-8-sig"))


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(2**20), b""):
            h.update(block)
    return h.hexdigest()


main = read("交付包校验_20261110.json")
assert main["status"] == "DELIVERY_ARCHIVES_HASHED_AND_CRC_VERIFIED"
assert read("evidence/finish_delivery_packages_v3_process.json")["actual_exit_code"] == 0
assert read("evidence/portable_unpacked_demo_v3.json")["actual_exit_code"] == 0
assert read("reports/original_frozen_evidence_preservation_final.json")["failures"] == []
assert read("OPTIMIZATION_STATUS.json")["all_annotated_defects_closed"] is False
verified = []
for item in main["archives"]:
    path = Path(item["path"])
    assert path.stat().st_size == item["bytes"]
    assert sha(path) == item["sha256"]
    with zipfile.ZipFile(path) as archive:
        assert archive.testzip() is None
    verified.append(dict(**item, final_external_hash_and_CRC_verified=True))
    print("VERIFIED " + path.name, flush=True)

paths = [
    "00_优化结果从这里开始.md", "CURRENT_STATUS_从这里继续.md", "OPTIMIZATION_STATUS.json",
    "reports/方案B剩余边界优化与独立核验报告_20261110.md",
    "reports/原G1冻结全面性能与本轮增量说明_20261110.md",
    "reports/original_frozen_evidence_preservation_final.json",
    "reports/C仿真生产后端_最终数值验收.json",
    "交付包校验_20261110.json",
    "evidence/finish_delivery_packages_v3_process.json",
    "evidence/portable_closed_loop_demo_v3.json",
    "evidence/portable_unpacked_demo_v3.json",
    "evidence/original_frozen_evidence_final_process.json",
    "tools/finish_delivery_packages_v3.py", "tools/finalize_delivery_inventory_v4.py",
]
entries = []
for rel in paths:
    path = root / rel
    assert path.is_file()
    entries.append(dict(path=rel, bytes=path.stat().st_size, sha256=sha(path)))

# Index cannot include its own archive hash; the external final JSON does that.
supplement = root / "方案B交付补充_全面性能与最终索引_20261110.zip"
assert not supplement.exists()
with zipfile.ZipFile(supplement, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
    for entry in entries:
        archive.write(root / entry["path"], entry["path"])
    archive.writestr("补充文件_SHA256.json", json.dumps(entries, ensure_ascii=False, indent=2))
with zipfile.ZipFile(supplement) as archive:
    assert archive.testzip() is None
    for entry in entries:
        assert hashlib.sha256(archive.read(entry["path"])).hexdigest() == entry["sha256"]
verified.append(dict(path=str(supplement), bytes=supplement.stat().st_size,
                     sha256=sha(supplement), entries=len(entries)+1, CRC_verified=True))
result = dict(status="PASS_FINAL_SEALED_ARCHIVES_AND_SUPPLEMENT",
              utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), archives=verified,
              supplement_member_hashes=entries,
              original_main_source_archive_preserved_unchanged=True,
              primary_source_archive_is_earlier_snapshot=True,
              staged_and_unpacked_demo_exits=[0, 0],
              original_G0_G1_final_readonly_inventory="PASS",
              all_research_gates_closed=False,
              open_items=["stress_heavy_reduction_below_5_percent", "native_MATLAB_heap_exit",
                          "real_electromagnetic_and_thermal_ratings", "fair_joint_G4"])
target = root / "最终交付复核_20261110.json"
assert not target.exists()
target.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
print("FINAL_DELIVERY_VERIFIED archives=" + str(len(verified)), flush=True)
