from pathlib import Path
import urllib.request,json,hashlib,zipfile,time
ROOT=Path(__file__).resolve().parents[1]
target=Path('E:/B_G1_toolchain_20261108_v2');target.mkdir(exist_ok=False)
request=urllib.request.Request('https://ziglang.org/download/index.json',headers={'User-Agent':'Mozilla/5.0'})
with urllib.request.urlopen(request,timeout=30) as response:data=json.load(response)
entry=data['0.13.0']['x86_64-windows'];url=entry['tarball'];assert url.startswith('https://ziglang.org/download/0.13.0/')
(ROOT/'evidence/compiler_official_release.json').write_text(json.dumps(entry,indent=2),encoding='utf-8')
archive=target/'zig_0.13.0_official.zip';total=0;started=time.time()
with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=30) as response,archive.open('xb') as output:
    while True:
        chunk=response.read(1024*1024)
        if not chunk:break
        output.write(chunk);total+=len(chunk)
        (ROOT/'evidence/toolchain_download_progress.json').write_text(json.dumps(dict(bytes=total,expected_bytes=int(entry['size']),elapsed_s=time.time()-started)),encoding='utf-8')
digest=hashlib.sha256(archive.read_bytes()).hexdigest();assert digest==entry['shasum'];assert total==int(entry['size'])
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None
    for name in z.namelist():assert (target/name).resolve().is_relative_to(target.resolve())
    z.extractall(target)
exe=next(target.glob('*/zig.exe'))
receipt=dict(status='OFFICIAL_PINNED_PORTABLE_COMPILER_HASH_VERIFIED',version='0.13.0',url=url,official_sha256=entry['shasum'],download_sha256=digest,bytes=total,compiler=str(exe),exe_sha256=hashlib.sha256(exe.read_bytes()).hexdigest(),global_install_or_MATLAB_install_change=False)
(ROOT/'evidence/native_compiler.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8')
print(json.dumps(receipt))
