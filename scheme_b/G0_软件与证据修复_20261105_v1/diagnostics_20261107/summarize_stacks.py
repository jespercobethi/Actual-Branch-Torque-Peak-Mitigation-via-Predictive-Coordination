from pathlib import Path
from datetime import datetime,timezone
import json,hashlib,struct

root=Path(__file__).resolve().parent
samples=[]
for tag in ['v4_7460','v6_16692','v7_3716']:
    stack=json.loads((root/f'{tag}_dbghelp_stack.json').read_text(encoding='utf-8'))
    modules=json.loads((root/f'{tag}_module_list.json').read_text(encoding='utf-8'))
    service=[];used={}
    for frame in stack['frames']:
        pc=int(frame['pc'],16)
        mod=next(m for m in modules if int(m['base'],16)<=pc<int(m['base'],16)+m['size'])
        path=Path(mod['path']);rva=pc-int(mod['base'],16)
        if path.name.lower()=='declarativeservices1.dll':service.append(rva)
        if str(path) not in used:
            data=path.read_bytes();nt=struct.unpack_from('<I',data,0x3c)[0]
            timestamp=struct.unpack_from('<I',data,nt+8)[0]
            raw_time=mod['timestamp'];expected=int(raw_time) if raw_time.isdigit() else int(datetime.fromisoformat(raw_time).timestamp())
            used[str(path)]=dict(path=str(path),sha256=hashlib.sha256(data).hexdigest(),pe_timestamp_matches_dump=(timestamp==expected))
    assert all(m['pe_timestamp_matches_dump'] for m in used.values())
    assert stack['memory_source_counts']['unavailable']==0 and len(service)>5
    samples.append(dict(tag=tag,dump=stack['dump'],dump_sha256=stack['dump_sha256'],exception_code=stack['exception_code'],
                        exception_thread_id=stack['exception_thread_id'],frames=len(stack['frames']),
                        declarative_services_offsets=[hex(rva) for rva in service],
                        declarative_services_fingerprint=hashlib.sha256(json.dumps(service).encode()).hexdigest(),
                        frame_module_images=list(used.values())))
same=len({x['declarative_services_fingerprint'] for x in samples})==1
assert same
result=dict(status='THREE_DUMPS_COMMON_NATIVE_SERVICE_STACK',samples=samples,
            all_three_service_sequences_identical=same,
            symbol_resolution='Nearest PE export plus displacement; private PDBs were not available. Module paths and RVAs are used for the fingerprint.',
            stack_unwinding='Microsoft DbgHelp StackWalk64, offline dump memory with timestamp-matching local PE image fallback',
            initial_corrupting_write_identified=False,all_native_crashes_proven_same_cause=False,
            live_process_attached=False,raw_dumps_uploaded=False,full_G0_pass=False,
            finished_utc=datetime.now(timezone.utc).isoformat())
(root/'native_stack_comparison.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(dict(samples=len(samples),common_module='DeclarativeServices1.dll',same_sequence=same,service_frames=len(samples[0]['declarative_services_offsets']),initial_corrupting_write_identified=False),ensure_ascii=True))
