"""Console-less Task Scheduler launcher for H22 v6d_p3 24-hour Route I fresh-seed & ablation campaign."""
import datetime
import os
import pathlib
import subprocess

TARGET_PS1 = (
    r"D:\方案B：电机参数化设计与实际支路转矩峰值约束协调"
    r"\B_联合预测控制与额定闭合_20261110_v12\g34_repair_20261113_v1"
    r"\run_h22_S_v6dp3_24h_20261228.ps1"
)
LOG_DIR = pathlib.Path(r"E:\B_G34_20261113_v1\g4\h22_fullsuite_20261119ag\logs")
WRAP_LOG = LOG_DIR / "S_v6dp3_noconsole_wrapper.log"
SUP_LOG = LOG_DIR / "S_v6dp3_supervisor_stdout.log"


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def main():
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env["TEMP"] = r"E:\B_G34_20261113_v1\_temp"
    env["TMP"] = env["TEMP"]
    cmd = [
        "powershell.exe",
        "-NoProfile",
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        TARGET_PS1,
    ]
    flags = subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP
    with WRAP_LOG.open("a", encoding="utf-8") as wl, SUP_LOG.open("ab") as sl:
        wl.write(f"[{utc_now()}] WRAPPER_START wrapper_pid={os.getpid()} flags=0x{flags:X}\n")
        wl.flush()
        proc = subprocess.Popen(
            cmd,
            stdin=subprocess.DEVNULL,
            stdout=sl,
            stderr=subprocess.STDOUT,
            env=env,
            creationflags=flags,
        )
        wl.write(f"[{utc_now()}] SPAWNED_SUPERVISOR pid={proc.pid}\n")
        wl.flush()
        code = proc.wait()
        wl.write(f"[{utc_now()}] SUPERVISOR_EXITED pid={proc.pid} exit_code={code}\n")
        wl.flush()
    raise SystemExit(code)


if __name__ == "__main__":
    main()
