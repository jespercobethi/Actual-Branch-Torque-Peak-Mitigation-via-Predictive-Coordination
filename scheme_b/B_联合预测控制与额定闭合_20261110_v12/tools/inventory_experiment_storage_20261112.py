"""Read-only filesystem allocation survey. No experiments, moves or deletions."""
from common import *
import os,math,time,ctypes,ctypes.wintypes as wt,shutil,collections
start=time.monotonic();kernel=ctypes.WinDLL('kernel32',use_last_error=True)
class STANDARD(ctypes.Structure):
 _fields_=[('AllocationSize',ctypes.c_longlong),('EndOfFile',ctypes.c_longlong),('NumberOfLinks',wt.DWORD),('DeletePending',ctypes.c_ubyte),('Directory',ctypes.c_ubyte)]
kernel.CreateFileW.argtypes=[wt.LPCWSTR,wt.DWORD,wt.DWORD,ctypes.c_void_p,wt.DWORD,wt.DWORD,wt.HANDLE];kernel.CreateFileW.restype=wt.HANDLE
kernel.GetFileInformationByHandleEx.argtypes=[wt.HANDLE,ctypes.c_int,ctypes.c_void_p,wt.DWORD];kernel.GetFileInformationByHandleEx.restype=wt.BOOL
kernel.CloseHandle.argtypes=[wt.HANDLE];kernel.GetCompressedFileSizeW.argtypes=[wt.LPCWSTR,ctypes.POINTER(wt.DWORD)];kernel.GetCompressedFileSizeW.restype=wt.DWORD
invalid=ctypes.c_void_p(-1).value;seen=set();errors=[];skipped=[];hardlinks=0;roots=[];categories=collections.defaultdict(lambda:dict(files=0,logical_bytes=0,allocated_bytes=0));allfiles=0;scope_categories=collections.defaultdict(lambda:collections.defaultdict(lambda:dict(files=0,logical_bytes=0,allocated_bytes=0)))

def native_path(path):
 s=str(path)
 return s if s.startswith('\\\\?\\') else '\\\\?\\'+s

def allocated(path,info):
 try:
  attrs=getattr(info,'st_file_attributes',0)
  if attrs&(0x800|0x200):
   high=wt.DWORD();ctypes.set_last_error(0);low=kernel.GetCompressedFileSizeW(native_path(path),ctypes.byref(high));error=ctypes.get_last_error()
   if low!=0xffffffff or error==0:return (high.value<<32)|low
  handle=kernel.CreateFileW(native_path(path),0,7,None,3,0,None)
  if handle==invalid:raise OSError(ctypes.get_last_error(),'CreateFileW allocationquery')
  try:
   standard=STANDARD()
   if not kernel.GetFileInformationByHandleEx(handle,1,ctypes.byref(standard),ctypes.sizeof(standard)):raise OSError(ctypes.get_last_error(),'FileStandardInfo')
   return int(standard.AllocationSize)
  finally:kernel.CloseHandle(handle)
 except Exception as e:errors.append(dict(path=str(path),operation='allocation_query',error=str(e),fallback='logicalrounded4KiB'));return math.ceil(info.st_size/4096)*4096

def kind(path):
 parts=[v.lower() for v in path.parts];s=path.suffix.lower()
 if s in ['.zip','.7z','.rar','.gz','.bz2','.xz']:return '压缩归档'
 if any(p.endswith('.aedtresults') for p in parts) or s in ['.aedt','.fld','.asol','.msh','.cmesh','.sm3']:return 'ANSYS工程和场网格结果'
 if any(p in ['.venv','site-packages'] for p in parts):return 'Python环境'
 if any('cache' in p for p in parts) or any(p=='build' for p in parts):return '构建和缓存'
 if s in ['.bin','.mat','.npz','.npy','.h5','.hdf5','.dat','.csv','.tsv']:return '仿真输入输出和数值数据'
 if s in ['.log','.dmp','.stackdump']:return '日志和崩溃证据'
 return '代码报告台账及其他'

def scan(path,scope,label):
 global allfiles,hardlinks
 total=dict(path=str(path),drive=path.drive.upper(),scope=scope,label=label,files=0,logical_bytes=0,allocated_bytes=0,duplicate_hardlink_bytes=0,children=collections.defaultdict(lambda:dict(files=0,logical_bytes=0,allocated_bytes=0)),second_level=collections.defaultdict(lambda:dict(files=0,logical_bytes=0,allocated_bytes=0)))
 def onerror(e):errors.append(dict(path=str(getattr(e,'filename',path)),operation='walk',error=str(e)))
 for directory,dirs,files in os.walk(path,followlinks=False,onerror=onerror):
  here=Path(directory);safe=[]
  for name in dirs:
   child=here/name
   if child.is_symlink() or child.is_junction():skipped.append(str(child))
   else:safe.append(name)
  dirs[:]=safe
  for name in files:
   p=here/name
   try:
    info=p.stat(follow_symlinks=False)
    if getattr(info,'st_file_attributes',0)&0x400:skipped.append(str(p));continue
    size=info.st_size;space=allocated(p,info);duplicate=0
    if info.st_nlink>1 and info.st_ino:
     key=(info.st_dev,info.st_ino)
     if key in seen:duplicate=space;space=0;hardlinks+=1
     else:seen.add(key)
    rel=p.relative_to(path);top=rel.parts[0] if len(rel.parts)>1 else '[根目录文件]';second='/'.join(rel.parts[:2]) if len(rel.parts)>2 else top
    total['files']+=1;total['logical_bytes']+=size;total['allocated_bytes']+=space;total['duplicate_hardlink_bytes']+=duplicate
    for bucket in [total['children'][top],total['second_level'][second],categories[kind(p)],scope_categories[scope][kind(p)]]:bucket['files']+=1;bucket['logical_bytes']+=size;bucket['allocated_bytes']+=space
    allfiles+=1
    if allfiles%1000==0:write(ROOT/'evidence/storage_inventory_progress_20261112.json',dict(utc=utc(),phase='READ_ONLY_METADATA_SCAN',files=allfiles,current_root=str(path),elapsed_s=time.monotonic()-start))
   except Exception as e:errors.append(dict(path=str(p),operation='stat',error=str(e)))
 total['children']=[dict(name=k,**v) for k,v in total['children'].items()];total['children'].sort(key=lambda q:q['allocated_bytes'],reverse=True);total['second_level']=[dict(name=k,**v) for k,v in total['second_level'].items()];total['second_level'].sort(key=lambda q:q['allocated_bytes'],reverse=True)
 roots.append(total);print('STORAGE_ROOT '+str(path)+' files='+str(total['files'])+' allocated_GiB='+str(total['allocated_bytes']/2**30),flush=True)
 write(ROOT/'evidence/storage_inventory_partial_20261112.json',dict(utc=utc(),roots=roots,total_files=allfiles,scan_errors=errors,skipped_reparse_points=skipped))

for p,label in [(BASE,'方案B主目录与原始/冻结资料')]+[(p,'D盘辅助验证和校准') for p in sorted(Path('D:/').glob('B_*')) if p.is_dir()]:scan(p,'scheme_B',label)
for p in sorted(Path('E:/').iterdir()):
 if p.is_dir() and p.name.lower().startswith('b_'):
  label='历史G0/G1运行与环境'
  if p.name in ['B_remaining_20261108_v1','B_remaining_optimization_20261109_v4']:label='早期电磁/热与控制原始工作数据'
  elif p.name=='B_five_optimization_20261110_v6':label='V6五项优化'
  elif p.name=='B_commonmode_energy_model_20261110_v10':label='V10控制电磁联合阶段'
  elif p.name=='B_joint_prediction_rating_20261110_v12':label='V12以后控制与额定修复'
  elif p.name=='B_scheme_workspaces_C_to_E_20261111_v1':label='C盘迁入及其后的E盘实验'
  elif 'toolchain' in p.name:label='编译工具链'
  elif 'native_build' in p.name:label='原生构建及编译缓存'
  elif 'prefs' in p.name:label='隔离MATLAB设置'
  scan(p,'scheme_B',label)
for path,label in [('D:/Three motors journal','共享三电机原始工程'),('D:/三电机论文复现包_20261011','共享历史论文复现包'),('D:/三电机Origin绘图数据_20261011','共享绘图数据')]:
 p=Path(path)
 if p.exists():scan(p,'shared_original',label)
move=read(ROOT/'reports/C盘实验目录迁移与清除_20261111.json');assert all(not Path(p).exists() for p in move['source_directories'])
drives=[]
for drive in ['C:/','D:/','E:/']:
 u=shutil.disk_usage(drive);selected=[r for r in roots if r['scope']=='scheme_B' and r['drive']==drive[:2]];shared=[r for r in roots if r['scope']=='shared_original' and r['drive']==drive[:2]];drives.append(dict(drive=drive[:2],total_bytes=u.total,used_bytes=u.used,free_bytes=u.free,scheme_B_allocated_bytes=sum(r['allocated_bytes'] for r in selected),scheme_B_logical_bytes=sum(r['logical_bytes'] for r in selected),shared_original_allocated_bytes=sum(r['allocated_bytes'] for r in shared)))
write(ROOT/'reports/实验磁盘占用盘点_20261112.json',dict(utc=utc(),status='READ_ONLY_STORAGE_INVENTORY_COMPLETE',experiment_state='ROUND_COMPLETE',last_segment='round_20261112_r1',last_segment_actual_exit_code=read(ROOT/'evidence/round_20261112_finish_process.json')['actual_exit_code'],roots=roots,drives=drives,file_type_totals=[dict(category=k,**v) for k,v in categories.items()],scope_file_type_totals={scope:[dict(category=k,**v) for k,v in values.items()] for scope,values in scope_categories.items()},all_files=allfiles,allocation_method='WindowsFileStandardInfo.AllocationSize; compressed/sparsefileusesGetCompressedFileSizeW; hardlinkdataonlyonce; filesystemdirectory/MFTmetadataexcluded',allocation_errors_or_fallbacks=errors,skipped_reparse_points=skipped,duplicate_hardlink_paths=hardlinks,installed_MATLAB_ANSYS_and_unrelated_data_not_counted=True,C_owned_experiment_directories_absent=True,no_simulations_or_deletions_or_moves_performed=True,elapsed_s=time.monotonic()-start))
print('READ_ONLY_STORAGE_INVENTORY_COMPLETE files='+str(allfiles)+' elapsed_s='+str(time.monotonic()-start),flush=True)
