from pathlib import Path
import json,hashlib,datetime
root=Path(__file__).resolve().parents[1]
source=(root/'tools/run_csim_numeric_readbacks.ps1').read_text(encoding='utf-8').replace('tools/csim_readback_entry.m','tools/csim_numeric_readback_entry.m').replace('evidence/csim_readback_','evidence/csim_readback_v2_').replace('logs/csim_readback_','logs/csim_readback_v2_').replace('B4_CsimRead_','B4_CsimRead2_')
assert 'tools/csim_numeric_readback_entry.m' in source
target=root/'tools/run_csim_numeric_readbacks_v2.ps1';assert not target.exists();target.write_text(source,encoding='utf-8')
(root/'evidence/csim_readback_v2_source_freeze.json').write_text(json.dumps(dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),files=[dict(path=str(p.relative_to(root)),sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in [root/'tools/csim_numeric_readback_entry.m',target]],correction='Runnerpointedatnonexistententry; originalfailedattemptretained, no numericoutputsproduced'),indent=2),encoding='utf-8');print(target)
