from pathlib import Path
from datetime import datetime, timezone
import ctypes as C
from ctypes import wintypes as W
import io, json, struct, sys, hashlib, traceback
from minidump.minidumpfile import MinidumpFile
from minidump.streams.ContextStream import CONTEXT
from win32more.Windows.Win32.System.Diagnostics.Debug import STACKFRAME64, SYMBOL_INFOW, IMAGEHLP_CBA_READ_MEMORY

root=Path(__file__).resolve().parent
dump=Path(sys.argv[1]);tag=sys.argv[2]
data=dump.read_bytes()
assert data[:4]==b'MDMP'
md=MinidumpFile.parse(str(dump));reader=md.get_reader()
modules=md.modules.modules
exception=md.exception.exception_records[0]
nstreams,dir_rva=struct.unpack_from('<II',data,8)
exception_rva=next(struct.unpack_from('<III',data,dir_rva+12*i)[2] for i in range(nstreams) if struct.unpack_from('<I',data,dir_rva+12*i)[0]==6)
code=struct.unpack_from('<I',data,exception_rva+8)[0]
context_bytes=data[exception.ThreadContext.Rva:exception.ThreadContext.Rva+exception.ThreadContext.DataSize]
context=CONTEXT.parse(io.BytesIO(context_bytes))
context_buffer=C.create_string_buffer(context_bytes)
dbg=C.WinDLL('C:/Windows/System32/dbghelp.dll',use_last_error=True)
handle=C.c_void_p(0x12345678)
BOOL=W.BOOL;DWORD=W.DWORD;U64=C.c_ulonglong;PVOID=C.c_void_p
READ=C.WINFUNCTYPE(BOOL,PVOID,U64,PVOID,DWORD,C.POINTER(DWORD))
MODBASE=C.WINFUNCTYPE(U64,PVOID,U64)
SYMCALLBACK=C.WINFUNCTYPE(BOOL,PVOID,DWORD,U64,U64)
dbg.SymSetOptions.argtypes=[DWORD];dbg.SymSetOptions.restype=DWORD
dbg.SymInitializeW.argtypes=[PVOID,W.LPCWSTR,BOOL];dbg.SymInitializeW.restype=BOOL
dbg.SymLoadModuleExW.argtypes=[PVOID,PVOID,W.LPCWSTR,W.LPCWSTR,U64,DWORD,PVOID,DWORD];dbg.SymLoadModuleExW.restype=U64
dbg.SymRegisterCallbackW64.argtypes=[PVOID,SYMCALLBACK,U64];dbg.SymRegisterCallbackW64.restype=BOOL
dbg.SymFunctionTableAccess64.argtypes=[PVOID,U64];dbg.SymFunctionTableAccess64.restype=PVOID
dbg.StackWalk64.argtypes=[DWORD,PVOID,PVOID,C.POINTER(STACKFRAME64),PVOID,READ,PVOID,MODBASE,PVOID];dbg.StackWalk64.restype=BOOL
dbg.SymFromAddrW.argtypes=[PVOID,U64,C.POINTER(U64),C.POINTER(SYMBOL_INFOW)];dbg.SymFromAddrW.restype=BOOL
dbg.SymCleanup.argtypes=[PVOID];dbg.SymCleanup.restype=BOOL
images={};memory_source_counts={'dump':0,'local_matching_image':0,'unavailable':0}

def module_at(address):
    return next((m for m in modules if m.baseaddress<=address<m.endaddress),None)

def image_memory(address,size):
    mod=module_at(address)
    if mod is None or not Path(mod.name).is_file():
        raise ValueError('No local module image for address')
    if mod.name not in images:
        raw=Path(mod.name).read_bytes();nt=struct.unpack_from('<I',raw,0x3c)[0]
        assert raw[nt:nt+4]==b'PE\0\0'
        timestamp=struct.unpack_from('<I',raw,nt+8)[0]
        dump_timestamp=mod.timestamp
        if hasattr(dump_timestamp,'timestamp'):
            dump_timestamp=int(dump_timestamp.timestamp())
        if int(dump_timestamp)!=timestamp:
            raise ValueError('Local PE timestamp differs from dump module')
        count=struct.unpack_from('<H',raw,nt+6)[0];opt_size=struct.unpack_from('<H',raw,nt+20)[0]
        headers=struct.unpack_from('<I',raw,nt+24+60)[0]
        sections=[]
        for i in range(count):
            off=nt+24+opt_size+40*i
            vsize,va,rsize,rptr=struct.unpack_from('<IIII',raw,off+8)
            sections.append((va,vsize,rsize,rptr))
        images[mod.name]=(raw,headers,sections)
    raw,headers,sections=images[mod.name];rva=address-mod.baseaddress
    if rva+size<=headers:
        return raw[rva:rva+size]
    for va,vsize,rsize,rptr in sections:
        if va<=rva and rva+size<=va+max(vsize,rsize):
            start=rva-va
            available=max(0,min(size,rsize-start))
            return raw[rptr+start:rptr+start+available]+bytes(size-available)
    raise ValueError('RVA not in a local image section')

def memory(address,size):
    try:
        value=reader.read(address,size)
        if len(value)!=size:
            raise ValueError('Short dump read')
        memory_source_counts['dump']+=1
        return value
    except Exception:
        try:
            value=image_memory(address,size)
            memory_source_counts['local_matching_image']+=1
            return value
        except Exception:
            memory_source_counts['unavailable']+=1
            raise

@READ
def read_memory(process,address,buffer,size,read_count):
    try:
        value=memory(address,size);C.memmove(buffer,value,len(value))
        if read_count:read_count[0]=len(value)
        return 1
    except Exception:
        if read_count:read_count[0]=0
        return 0

@MODBASE
def module_base(process,address):
    mod=module_at(address)
    return mod.baseaddress if mod else 0

@SYMCALLBACK
def symbol_callback(process,action,callback_data,user):
    if action==6:  # CBA_READ_MEMORY, documented DbgHelp callback.
        request=C.cast(callback_data,C.POINTER(IMAGEHLP_CBA_READ_MEMORY)).contents
        return read_memory(process,request.addr,request.buf,request.bytes,request.bytesread)
    return 0

def symbol(address):
    mod=module_at(address)
    mod_name=Path(mod.name).name if mod else 'unmapped'
    buffer=C.create_string_buffer(C.sizeof(SYMBOL_INFOW)+2048*C.sizeof(C.c_wchar))
    info=C.cast(buffer,C.POINTER(SYMBOL_INFOW));info.contents.SizeOfStruct=C.sizeof(SYMBOL_INFOW);info.contents.MaxNameLen=2048
    displacement=U64()
    if dbg.SymFromAddrW(handle,address,C.byref(displacement),info):
        name=C.wstring_at(C.addressof(buffer)+SYMBOL_INFOW.Name.offset,info.contents.NameLen)
        return f'{mod_name}!{name}+0x{displacement.value:x}'
    return f'{mod_name}+0x{address-mod.baseaddress:x}' if mod else hex(address)

result=dict(status='RUNNING',dump=str(dump),dump_sha256=hashlib.sha256(data).hexdigest(),
            exception_code=f'0x{code:08x}',exception_thread_id=exception.ThreadId,
            exception_address=hex(exception.ExceptionRecord.ExceptionAddress),
            engine='Windows System32 DbgHelp StackWalk64 with offline dump memory callbacks',
            live_process_attached=False,remote_dump_upload=False,frames=[])
initialized=False
try:
    dbg.SymSetOptions(0x2|0x4|0x200|0x80000)  # undecorate, deferred, fail-critical, no prompts.
    if not dbg.SymInitializeW(handle,'E:/G0_DebugSymbols_20261107',False):
        raise OSError(C.get_last_error(),'SymInitializeW failed')
    initialized=True;dbg.SymRegisterCallbackW64(handle,symbol_callback,0)
    loaded=0
    for mod in modules:
        if Path(mod.name).is_file():
            if dbg.SymLoadModuleExW(handle,None,mod.name,None,mod.baseaddress,mod.size,None,0):loaded+=1
    result['registered_modules']=loaded
    frame=STACKFRAME64()
    frame.AddrPC.Offset=context.Rip;frame.AddrFrame.Offset=context.Rbp;frame.AddrStack.Offset=context.Rsp
    frame.AddrPC.Mode=3;frame.AddrFrame.Mode=3;frame.AddrStack.Mode=3
    result['frames'].append(dict(index=0,pc=hex(context.Rip),sp=hex(context.Rsp),symbol=symbol(context.Rip)))
    seen={(context.Rip,context.Rsp)}
    for i in range(1,65):
        ok=dbg.StackWalk64(0x8664,handle,C.c_void_p(exception.ThreadId),C.byref(frame),context_buffer,read_memory,C.cast(dbg.SymFunctionTableAccess64,PVOID),module_base,None)
        if not ok:
            result['unwind_stop']='StackWalk64 returned false';break
        pc,sp=int(frame.AddrPC.Offset),int(frame.AddrStack.Offset)
        if not pc or (pc,sp) in seen:
            if i==1 and (pc,sp) in seen:continue
            result['unwind_stop']='End or repeated frame';break
        seen.add((pc,sp))
        result['frames'].append(dict(index=len(result['frames']),pc=hex(pc),sp=hex(sp),symbol=symbol(pc)))
    result['status']='COMPLETED_OFFLINE_STACKWALK'
except Exception as error:
    result.update(status='FAILED',error=str(error),traceback=traceback.format_exc())
finally:
    if initialized:dbg.SymCleanup(handle)
    result.update(memory_source_counts=memory_source_counts,finished_utc=datetime.now(timezone.utc).isoformat())
    (root/f'{tag}_dbghelp_stack.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    (root/f'{tag}_module_list.json').write_text(json.dumps([dict(path=m.name,base=hex(m.baseaddress),size=m.size,timestamp=str(m.timestamp)) for m in modules],ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=True),flush=True)
if result['status']=='FAILED':raise SystemExit(1)
