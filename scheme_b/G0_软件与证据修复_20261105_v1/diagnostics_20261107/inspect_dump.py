from pathlib import Path
import os, sys, json, hashlib, traceback
from datetime import datetime, timezone

root = Path(__file__).resolve().parent
dump = Path(sys.argv[1])
tag = sys.argv[2]
os.environ['WINDBG_DIR'] = r'C:\Windows\System32'
symbols = Path('E:/G0_DebugSymbols_20261107')
symbols.mkdir(exist_ok=True)
record = dict(dump=str(dump), sha256=hashlib.sha256(dump.read_bytes()).hexdigest(),
              debugger_engine='C:/Windows/System32/dbgeng.dll', live_process_attached=False,
              raw_dump_uploaded=False, started_utc=datetime.now(timezone.utc).isoformat(), status='RUNNING')
status_file = root / f'{tag}_debugger_status.json'
status_file.write_text(json.dumps(record, indent=2), encoding='utf-8')
dbg = None
try:
    from pybag import CrashDbg
    dbg = CrashDbg()
    dbg.cmd('.sympath srv*E:\\G0_DebugSymbols_20261107*https://msdl.microsoft.com/download/symbols')
    dbg.load_dump(str(dump))
    commands = ['.lastevent', '.ecxr', 'k 60', '~', '~* k 5',
                'lm m libxml2', 'lm m addons_registry_core', 'lm m libmwflhttpclient_core',
                'lm m libmwxmlutils', 'lm m clr', 'lm m ntdll']
    with (root / f'{tag}_stack.raw.txt').open('w', encoding='utf-8') as output:
        for command in commands:
            text = dbg.cmd(command)
            output.write('\nCOMMAND: '+command+'\n'+text+'\n')
            output.flush()
            print('DUMP_COMMAND_COMPLETED '+command, flush=True)
    record['status'] = 'COMPLETED'
except Exception as error:
    record.update(status='FAILED', error=str(error), traceback=traceback.format_exc())
    print(traceback.format_exc(), flush=True)
finally:
    record['finished_utc'] = datetime.now(timezone.utc).isoformat()
    status_file.write_text(json.dumps(record, indent=2), encoding='utf-8')
    if dbg is not None:
        try:
            dbg.Release()
        except Exception:
            pass
if record['status'] != 'COMPLETED':
    raise SystemExit(1)
