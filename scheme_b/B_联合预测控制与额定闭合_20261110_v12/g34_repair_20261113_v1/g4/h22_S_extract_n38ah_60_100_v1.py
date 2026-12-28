"""Additive extractor for official ANSYS ArnoldMagnetics N38AH 60C and 100C records.

Reproduces the exact extraction formula of tools/g2_material_grade_audit.py,
verifies 100% equality against the untouched existing 20C/80C/120C JSONs, and
writes only N38AH_60C.json and N38AH_100C.json without touching existing files.
"""
import hashlib
import json
from pathlib import Path
import re
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
from g34_common import guard, read, sha, utc

AMAT = Path(r"E:\AnsysEM\v242\Win64\syslib\ArnoldMagnetics.amat")
MAT_DIR = Path(r"E:\B_G2_em_20261113_v1\materials")


def extract_record(text, source_sha, grade, T):
    name = f"Arnold_Magnetics_{grade}_{T}C"
    m = re.search(
        r"^\$begin '" + re.escape(name) + r"'\s.*?^\$end '" + re.escape(name) + r"'\s*$",
        text,
        re.M | re.S,
    )
    assert m, f"Missing material block {name}"
    block = m.group(0)
    p = np.array([
        [float(h), float(b)]
        for h, b in re.findall(
            r"\$begin 'Coordinate'\s+X=([^\r\n]+)\s+Y=([^\r\n]+)\s+\$end 'Coordinate'",
            block,
        )
    ])
    assert len(p) > 10 and p[-1, 0] == 0.0, (name, len(p), p[-1])
    Br = float(p[-1, 1])
    J = p[:, 1] - 4e-7 * np.pi * p[:, 0]
    cross = np.flatnonzero((J[:-1] <= 0) & (J[1:] >= 0))
    assert len(cross) == 1, (name, cross)
    k = int(cross[0])
    Hci = float(np.interp(0, J[k : k + 2], p[k : k + 2, 0]))
    slope = float(np.polyfit(p[-6:, 0], p[-6:, 1], 1)[0])
    bad = np.flatnonzero(np.abs(p[:, 1] - (Br + slope * p[:, 0])) > 0.01 * Br)
    knee = float(p[min(int(bad[-1]) + 1, len(p) - 1), 0])
    coerc = float(re.search(r"Magnitude='([^']+)A_per_meter'", block).group(1))
    return dict(
        name=name,
        grade=grade,
        temperature_C=T,
        source=str(AMAT),
        source_sha256=source_sha,
        block_sha256=hashlib.sha256(block.encode()).hexdigest(),
        BH_points=p.tolist(),
        curve_type="normal",
        H_unit="A/m",
        B_unit="T",
        coercivity_magnitude_A_m=coerc,
        Br_T=Br,
        Hcj_A_m=Hci,
        linearity_boundary_1percent_Br_H_A_m=knee,
        recoil_relative_permeability=slope / (4e-7 * np.pi),
        physical_batch_identified=False,
    )


def main():
    guard()
    text = AMAT.read_text(encoding="utf-8-sig")
    source_sha = sha(AMAT)

    # Strict regression check against untouched 20C / 80C / 120C JSON records.
    for T in (20, 80, 120):
        expected = read(MAT_DIR / f"N38AH_{T}C.json")
        recomputed = extract_record(text, source_sha, "N38AH", T)
        assert recomputed == expected, f"Mismatch on N38AH_{T}C.json"
    print("REGRESSION_MATCH_20_80_120_OK", flush=True)

    # Extract official 60C and 100C records additively (never overwrite).
    for T in (60, 100):
        target = MAT_DIR / f"N38AH_{T}C.json"
        rec = extract_record(text, source_sha, "N38AH", T)
        if target.exists():
            assert read(target) == rec, f"Existing {target} differs"
            status = "ALREADY_EXACT"
        else:
            with target.open("x", encoding="utf-8", newline="\n") as fh:
                json.dump(rec, fh, ensure_ascii=False, indent=2, allow_nan=False)
                fh.write("\n")
            status = "WRITTEN_NEW"
        print(
            f"N38AH_{T}C {status}: Br={rec['Br_T']}, Hcj={rec['Hcj_A_m']:.1f}, "
            f"knee={rec['linearity_boundary_1percent_Br_H_A_m']}, mu_r={rec['recoil_relative_permeability']:.6f}, "
            f"sha256={sha(target)}",
            flush=True,
        )
    guard()


if __name__ == "__main__":
    main()
