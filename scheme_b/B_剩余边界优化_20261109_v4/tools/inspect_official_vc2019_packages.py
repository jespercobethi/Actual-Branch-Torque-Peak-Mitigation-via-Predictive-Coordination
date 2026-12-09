from pathlib import Path
import urllib.request,json,hashlib
root=Path(__file__).resolve().parents[1]
folder=Path('E:/B_remaining_optimization_20261109_v4/official_vc2019_metadata');folder.mkdir(exist_ok=False)
def get(url,name):
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=45) as r:data=r.read();final=r.url
    (folder/name).write_bytes(data);return json.loads(data.decode('utf-8-sig')),dict(url=url,actual_url=final,sha256=hashlib.sha256(data).hexdigest())
channel,cmeta=get('https://aka.ms/vs/16/release/channel','channel.json')
item=next(x for x in channel['channelItems'] if x['id']=='Microsoft.VisualStudio.Manifests.VisualStudio')
payload=item['payloads'][0];manifest,mmeta=get(payload['url'],'catalog.json')
if 'sha256' in payload:assert mmeta['sha256'].lower()==payload['sha256'].lower()
selected=[]
for p in manifest['packages']:
    name=p['id']
    if name.startswith('Microsoft.VC.14.29') and any(key in name for key in ['Tools.HostX64.TargetX64','CRT.x64.Desktop','CRT.Headers','Tools.HostX64.Resources','MSPDB','CRT.x64.OneCore']):
        selected.append(dict(id=name,version=p.get('version'),type=p.get('type'),payloads=p.get('payloads'),dependencies=p.get('dependencies')))
receipt=dict(status='OFFICIAL_VS2019_PACKAGE_METADATA_READ_ONLY',channel=cmeta,catalog=mmeta,selected=selected,system_install_performed=False)
(root/'evidence/official_vc2019_package_inventory.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8')
print(json.dumps(receipt,indent=2))
