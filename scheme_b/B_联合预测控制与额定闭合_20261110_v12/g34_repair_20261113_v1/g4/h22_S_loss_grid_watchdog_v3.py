"""External process watchdog catches blocking vendor RPCs and caps private RAM (v2: null-counter race safe).

Only descendants of this newly spawned worker are eligible for timeout cleanup.
Never terminates license/services. Failures stop the batch; no automatic retry.
Uses g4_memory_monitor_v1.memory_sample so a vanishing helper process during
CLOSE_DESKTOP refreshes instead of crashing on PrivateMemorySize64=None.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
from g34_common import W34, E34, read, write, sha, guard, event, utc
from g4_memory_monitor_v1 import memory_sample


def process_snapshot():
    script = "[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false); Get-CimInstance Win32_Process|Select-Object ProcessId,ParentProcessId,Name,CommandLine,CreationDate|ConvertTo-Json -Compress -Depth 3"
    result = subprocess.run(['powershell', '-NoProfile', '-Command', script], capture_output=True, timeout=15)
    assert result.returncode == 0
    return json.loads(result.stdout.decode('utf-8-sig'))


def descendants(rows, pid):
    chosen = {pid}
    changed = True
    while changed:
        changed = False
        for row in rows:
            if row['ParentProcessId'] in chosen and row['ProcessId'] not in chosen:
                chosen.add(row['ProcessId'])
                changed = True
    return [r for r in rows if r['ProcessId'] in chosen]


def memory_rows(ids):
    if not ids:
        return []
    command = 'Get-Process -Id ' + ','.join(str(i) for i in ids) + " -ErrorAction SilentlyContinue|Select-Object Id,ProcessName,PrivateMemorySize64|ConvertTo-Json -Compress"
    result = subprocess.run(['powershell', '-NoProfile', '-Command', command], capture_output=True, timeout=15)
    if not result.stdout.strip():
        return []
    data = json.loads(result.stdout.decode('utf-8-sig'))
    return data if isinstance(data, list) else [data]


def main(job_file):
    guard()
    job = read(job_file)
    label = job['label']
    assert len(job['points']) <= 8
    control = W34 / 'g4/h22_fullsuite_20261119ag/control' / label
    control.mkdir(parents=True, exist_ok=False)
    log = control / 'stdout.log'
    worker = HERE / 'h22_S_loss_grid_worker_v2.py'
    command = [sys.executable, '-B', '-X', 'utf8', str(worker), '--job', str(job_file)]
    with log.open('xb') as stream:
        child = subprocess.Popen(command, stdout=stream, stderr=subprocess.STDOUT, env=dict(os.environ))
        started = time.monotonic()
        last_stage = None
        last_changed = started
        history = []
        owned = []
        reason = None
        progress = W34 / 'g4/h22_fullsuite_20261119ag/models' / label / 'worker_progress.json'
        while child.poll() is None:
            time.sleep(5)
            private, owned, telemetry, measurement_stop = memory_sample(child, process_snapshot, descendants, memory_rows)
            if measurement_stop == 'CHILD_EXITED':
                break
            now = time.monotonic()
            stage = 'BUILD_START'
            completed = 0
            if progress.exists():
                try:
                    p = read(progress)
                    stage = (p.get('stage'), len(p.get('points', [])), p.get('heartbeat'))
                    completed = len(p.get('points', []))
                except (json.JSONDecodeError, OSError):
                    stage = last_stage
            if stage != last_stage:
                last_stage = stage
                last_changed = now
            sample = dict(
                utc=utc(), elapsed_s=now - started, stage=stage, stage_age_s=now - last_changed,
                private_bytes=private, completed=completed, memory_refreshes=telemetry,
                processes=[dict(pid=r['ProcessId'], parent=r['ParentProcessId'], name=r['Name'], command=r['CommandLine']) for r in owned],
            )
            history.append(sample)
            write(control / 'watchdog_partial.json', dict(command=command, samples=history))
            limit = 360 if stage == 'BUILD_START' or (isinstance(stage, tuple) and stage[0] == 'BUILD_START') else 150
            if measurement_stop:
                reason = measurement_stop
            elif private > 2.5 * 1024 ** 3:
                reason = 'OWNED_PRIVATE_MEMORY_EXCEEDED_2P5_GIB'
            if now - last_changed > limit:
                reason = 'STAGE_RPC_HARD_TIMEOUT_' + str(stage)
            if now - started > 3300:
                reason = 'LOSS_TOTAL_HARD_TIMEOUT_3300S'
            if reason:
                # Save identities first; only verified descendants are stopped.
                eligible = [r for r in owned if r['Name'].lower() in ('python.exe', 'ansysedt.exe', 'maxwell2dcomengine.exe', 'maxwell2d.exe')]
                assert all(r['ProcessId'] != os.getpid() for r in eligible)
                write(control / 'termination_before.json', dict(reason=reason, owned=owned, targets=eligible, license_or_service_actions=0))
                ids = [r['ProcessId'] for r in reversed(eligible)]
                if ids:
                    # Recheck current identities to avoid terminating a reused PID.
                    ps = ""
                    for r in reversed(eligible):
                        quoted = (r.get('CommandLine') or '').replace("'", "''")
                        ps += f"$q=Get-CimInstance Win32_Process -Filter 'ProcessId={r['ProcessId']}'; if($q -and $q.Name -eq '{r['Name']}' -and $q.ParentProcessId -eq {r['ParentProcessId']} -and $q.CommandLine -eq '{quoted}'){{Stop-Process -Id {r['ProcessId']} -Force -ErrorAction SilentlyContinue}}; "
                    subprocess.run(['powershell', '-NoProfile', '-Command', ps], capture_output=True, timeout=20)
                break
        try:
            code = child.wait(timeout=20)
        except subprocess.TimeoutExpired:
            code = None
    receipt = dict(
        utc=utc(), label=label, command=command, job_sha256=sha(job_file), worker_sha256=sha(worker),
        actual_exit_code=code, hard_timeout_or_memory_stop=reason, samples=history, log=str(log), log_sha256=sha(log),
        no_automatic_retry=True, license_or_service_actions=0,
    )
    result = W34 / 'g4/h22_fullsuite_20261119ag/models' / label / 'worker_result.json'
    receipt['worker_result'] = str(result) if result.exists() else None
    receipt['complete'] = code == 0 and reason is None and result.exists() and read(result)['status'] == 'COMPLETE_SIGNED500_FINITE_LOSS_CASE'
    write(control / 'watchdog_result.json', receipt)
    guard()
    event(label, 'WATCHDOG_FINISHED', complete=receipt['complete'], actual_exit_code=code, reason=reason)
    if not receipt['complete']:
        raise SystemExit(1)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--job', required=True)
    a = p.parse_args()
    main(Path(a.job))
