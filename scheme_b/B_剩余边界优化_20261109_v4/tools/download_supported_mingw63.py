"""Project-local compiler explicitly listed by MathWorks for R2021b.

No registry, global PATH, MATLAB installation or user preferences are changed.
"""
from pathlib import Path,PurePosixPath
import urllib.request,json,hashlib,subprocess,time
root=Path(__file__).resolve().parents[1]
folder=Path('E:/B_remaining_optimization_20261109_v4/toolchain_mingw63');folder.mkdir(exist_ok=False)
relative='mingw-w64/Toolchains%20targetting%20Win64/Personal%20Builds/mingw-builds/6.3.0/threads-posix/seh/x86_64-6.3.0-release-posix-seh-rt_v5-rev2.7z'
urls=['https://downloads.sourceforge.net/project/'+relative,'https://phoenixnap.dl.sourceforge.net/project/'+relative,'https://pilotfiber.dl.sourceforge.net/project/'+relative]
archive=folder/'mingw63.7z';errors=[];start=time.time();received=None
for number,url in enumerate(urls):
    try:
        request=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'})
        target=archive if number==0 else folder/f'mingw63_attempt{number+1}.7z'
        with urllib.request.urlopen(request,timeout=45) as response,target.open('xb') as f:
            received=dict(requested_url=url,actual_url=response.url,headers=dict(response.headers))
            while block:=response.read(2**20):f.write(block)
        assert target.read_bytes()[:6]==b'7z\xbc\xaf\x27\x1c','Response is not a7zarchive'
        archive=target;break
    except Exception as e:errors.append(dict(url=url,error=str(e)));received=None
assert received,errors
listing=subprocess.run(['tar','-tf',str(archive)],capture_output=True,text=True,check=True).stdout.splitlines()
assert len(listing)>100
for name in listing:
    p=PurePosixPath(name.replace('\\','/'));assert not p.is_absolute() and '..' not in p.parts and ':' not in name,name
destination=folder/'extracted';destination.mkdir()
subprocess.run(['tar','-xf',str(archive),'-C',str(destination)],check=True)
compiler=destination/'mingw64/bin/gcc.exe';version=subprocess.run([str(compiler),'--version'],capture_output=True,text=True,check=True).stdout
assert '6.3.0' in version
receipt=dict(status='PROJECT_LOCAL_MINGW63_EXTRACTED_AND_VERSION_CHECKED',compiler=str(compiler),version_output=version,
    archive_sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),hash_is_local_download_identity_not_published_vendor_hash=True,archive_bytes=archive.stat().st_size,
    official_release_compiler_matrix='https://ww2.mathworks.cn/content/dam/mathworks/mathworks-dot-com/support/sysreq/files/system-requirements-release-2021b-supported-compilers.pdf',
    official_manual_download_instructions='https://www.mathworks.com/matlabcentral/answers/2153085-unable-to-install-mingw-w64-in-matlab2021b',download=received,prior_download_errors=errors,
    extraction_entries=len(listing),global_PATH_or_registry_or_MATLAB_install_modified=False,elapsed_s=time.time()-start)
(root/'evidence/supported_mingw63_toolchain.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in receipt.items() if k!='download'},indent=2))
