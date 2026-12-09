from pathlib import Path
import json,hashlib,datetime
root=Path(__file__).resolve().parents[1]
source=(root/'tools/run_bounded_readbacks.ps1').read_text(encoding='utf-8').replace('bounded_readback_','csim_readback_').replace('bounded_readback_entry.m','csim_numeric_readback_entry.m').replace('B4_BoundedRead_','B4_CsimRead_')
target=root/'tools/run_csim_numeric_readbacks.ps1';assert not target.exists();target.write_text(source,encoding='utf-8')
files=[root/'tools/csim_numeric_readback_entry.m',target]
(root/'evidence/csim_readback_source_freeze.json').write_text(json.dumps(dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),files=[dict(path=str(p.relative_to(root)),sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in files],purpose='Independentread-onlyMATLABphysicalidentitiesonthecanonical96Cdatasets'),indent=2),encoding='utf-8');print(target)
