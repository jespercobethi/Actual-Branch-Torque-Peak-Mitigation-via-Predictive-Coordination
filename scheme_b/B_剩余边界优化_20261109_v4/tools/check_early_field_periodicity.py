from pathlib import Path
import json,csv,numpy as np
root=Path(__file__).resolve().parents[1]
report=dict(status='DIAGNOSTIC_FROM_EXISTING_B6_WAVEFORMS_NO_NEW_SOLVE',checks=[])
for name in ['B6_Q80_TimeCoarse','B6_Q80_TimeFine','B6_Q80_MeshFine']:
    rows=list(csv.DictReader((root/f'em/{name}_verified_waveforms.csv').open(encoding='utf-8')));t=np.array([float(r['time_s']) for r in rows])
    for end in [.10,.15,.20]:
        a=(t>=end-.1-1e-9)&(t<=end-.05+1e-9);b=(t>=end-.05-1e-9)&(t<=end+1e-9);metrics={}
        for key in ['Moving1.Torque','CoreLoss','SolidLoss','StrandedLoss','verified_lambda_d_Wb','verified_lambda_q_Wb']:
            v=np.array([float(r[key]) for r in rows]);va,vb=v[a],v[b];ma=np.trapezoid(va,t[a])/(t[a][-1]-t[a][0]);mb=np.trapezoid(vb,t[b])/(t[b][-1]-t[b][0]);floor=130.4 if key=='Moving1.Torque' else 1e-4
            metrics[key+'_mean_relative']=float(abs(ma-mb)/max(abs(ma),abs(mb),floor))
            if key.startswith('verified_lambda') or key=='Moving1.Torque':
                ref=np.interp(t[b]-.05,t[a],va);den=max(float(np.sqrt(np.mean(vb**2))),130.4 if key=='Moving1.Torque' else .001)
                metrics[key+'_wave_RMS_relative']=float(np.sqrt(np.mean((ref-vb)**2))/den)
        report['checks'].append(dict(case=name,end_s=end,passed=all(v<=.01 for v in metrics.values()),maximum_metric=max(metrics.values()),metrics=metrics))
(root/'reports/early_field_periodicity_diagnostic.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps([{k:v for k,v in r.items() if k!='metrics'} for r in report['checks']],indent=2))
