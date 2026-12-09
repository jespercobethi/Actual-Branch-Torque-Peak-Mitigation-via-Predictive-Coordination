"""Short-lived CLI; the original MATLAB numerical worker stays alive."""
import sys,pathlib,json,time,uuid,os
spool=pathlib.Path(sys.argv[1]);command=sys.argv[2]
ready=json.loads((spool/'worker_ready.json').read_text(encoding='utf-8-sig'))
request=dict(id=uuid.uuid4().hex,command=command,contract=ready['contract'])
target=spool/'inbox'/f"{request['id']}.json";temp=target.with_suffix('.tmp')
temp.write_text(json.dumps(request),encoding='utf-8');os.replace(temp,target)
response=spool/'outbox'/target.name
deadline=time.monotonic()+180
while not response.exists():
    if time.monotonic()>deadline:raise TimeoutError('Numerical worker did not return a committed response')
    time.sleep(.1)
r=json.loads(response.read_text(encoding='utf-8-sig'))
assert r['id']==request['id'] and r['contract']==ready['contract'] and r['worker_pid']==ready['pid']
print(json.dumps(r,ensure_ascii=True))
sys.exit(0 if r['status']=='SUCCESS' else 1)
