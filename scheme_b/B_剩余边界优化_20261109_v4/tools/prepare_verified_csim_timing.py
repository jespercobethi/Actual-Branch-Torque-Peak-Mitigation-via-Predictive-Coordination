from pathlib import Path
import json,hashlib,datetime
root=Path(__file__).resolve().parents[1]
source=(root/'csim/closed_loop_simulator.c').read_text(encoding='utf-8')
source=source.replace('static void simulate(const Input*a,Output*o){','static volatile uint64_t csim_numeric_sink;\nstatic uint64_t consume_double(uint64_t h,double v){uint64_t bits;memcpy(&bits,&v,8);return (h^bits)*1099511628211ULL;}\nstatic void simulate(const Input*a,Output*o){')
old='integrate(x,u,&a->t,b,a->load[k],a->dt,a->sub);if(k%10==9)o->timing[k/10]=clock_ms()-begin;'
new='''integrate(x,u,&a->t,b,a->load[k],a->dt,a->sub);
  if(k%10==9){
   /*Consume EVERY periodproduct before timestamp; no dead-code sinking past
     the timer. This validation-only checksum overhead is INCLUDED. */
   uint64_t checksum=1469598103934665603ULL;uint32_t mi=k/10,r;size_t col;int j;
   for(j=0;j<14;j++)checksum=consume_double(checksum,x[j]);
   for(col=0;col<ns;col++)checksum=consume_double(checksum,state[col]);
   for(j=0;j<6;j++)checksum=consume_double(checksum,xi[j]);
   for(j=0;j<3;j++){checksum=consume_double(checksum,ms[j]);checksum=consume_double(checksum,iq[j]);}
   for(j=0;j<DG_COUNT;j++)checksum=consume_double(checksum,o->z[mi+a->no*j]);
   for(j=0;j<15;j++){checksum=consume_double(checksum,o->mon[mi+a->no*j]);checksum=consume_double(checksum,o->delta[mi+a->no*j]);checksum=consume_double(checksum,o->lo[mi+a->no*j]);checksum=consume_double(checksum,o->hi[mi+a->no*j]);}
   for(r=k-9;r<=k;r++){
    for(j=0;j<14;j++){checksum=consume_double(checksum,o->x[r+a->n*j]);checksum=consume_double(checksum,o->y[r+a->n*j]);}
    for(j=0;j<3;j++){checksum=consume_double(checksum,o->tau[r+a->n*j]);checksum=consume_double(checksum,o->Te[r+a->n*j]);checksum=consume_double(checksum,o->power[r+a->n*j]);checksum=consume_double(checksum,o->ireq[r+steps*j]);checksum=consume_double(checksum,o->iap[r+steps*j]);checksum=consume_double(checksum,o->sat[r+steps*j]);}
    for(j=0;j<6;j++){checksum=consume_double(checksum,o->u[r+steps*j]);checksum=consume_double(checksum,o->raw[r+steps*j]);}
    checksum=consume_double(checksum,o->energy[r]);
   }
   csim_numeric_sink=checksum;__asm__ __volatile__("" ::: "memory");o->timing[mi]=clock_ms()-begin;
  }'''
assert source.count(old)==1;source=source.replace(old,new)
target=root/'csim/closed_loop_simulator_verified.c';assert not target.exists();target.write_text(source,encoding='utf-8')
runner=(root/'tools/run_csim_all.py').read_text(encoding='utf-8').replace("work/'outputs'","work/'outputs_verified'").replace("work/'b4_closed_loop.exe'","work/'b4_closed_loop_verified.exe'").replace('csim_processes_partial','csim_verified_processes_partial').replace('csim_progress.json','csim_verified_progress.json').replace('csim_full_96_acceptance','csim_verified_full_96_acceptance').replace('csim_96_summary.csv','csim_verified_96_summary.csv')
runner=runner.replace("for f in freeze['source']:assert sha(f['path'])==f['sha256']", "for f in freeze['source']:\n    if not f['path'].endswith('b4_closed_loop.exe') and not f['path'].endswith('closed_loop_simulator.c'):assert sha(f['path'])==f['sha256']")
target=root/'tools/run_verified_csim_all.py';assert not target.exists();target.write_text(runner,encoding='utf-8')
protocol=dict(status='FROZEN_BEFORE_PROTECTED_CSIM_TIMING',utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),samples=576000,all96instance_first_periods_included=True,code_warmup_excluded=0,
    instrumentation='noinlineactor/current/monitor gateways, all numericproducts included involatileFNVchecksum BEFOREendtimestamp, compiler memorybarrier, checksumoverheadincluded',
    scope='FullCnumericperiodwithmeasurement/frame/referencevalueassembly,controller/monitor/outerhull,10chronologicalPI/physicalcap+voltageprojection+RK4plantstepsandtracememorystores. Rawreferencevaluespreloaded,notprofilegeneration. FileIO/cache/bufferallocationoutside. NohardwareWCET.',
    mathematical_policy_or_plant_changes=False,old_unprotected_timing_not_used_as_formal_acceptance=True,source_sha256=hashlib.sha256((root/'csim/closed_loop_simulator_verified.c').read_bytes()).hexdigest())
(root/'config/csim_verified_timing_protocol.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8');print(json.dumps(protocol,indent=2))
