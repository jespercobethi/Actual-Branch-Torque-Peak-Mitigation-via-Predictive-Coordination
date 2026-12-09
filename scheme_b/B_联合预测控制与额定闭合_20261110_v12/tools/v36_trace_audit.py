from v36_common import *
from shortdelay_binary import output
from v6_numeric import inputs
import re,numpy as np
header=(D36/'native/handoff_layout.h').read_text(encoding='utf-8')
indexes={name:int(value) for name,value in re.findall(r'^#define\s+(DG_\w+)\s+(\d+)\s*$',header,re.M)}
a=output(OLDROUND/'acceptance/S012__shortdelay_s900.bin');b=inputs(OLDROUND/'acceptance/S012_calibrated_input.bin')
k=int(np.argmin(a['x'][:,13]));j=k//10
names=['DG_BLADE_ACCEL','DG_CREDIT','DG_TOTAL','DG_ACTIVATION','DG_BASE_TOTAL','DG_RAW_CAP_TOTAL','DG_SHAPE_DELAY_S']
rows=[]
for t in range(max(0,j-30),min(len(a['packet']),j+31)):
 row=dict(t=float(b['t'][10*t]),blade_speed_deg_s=float(a['x'][10*t,13]*180/np.pi),measured_speed_deg_s=float(a['measurements'][10*t,13]*180/np.pi),recovery_fraction=float(a['packet'][t,78]))
 row.update({name:float(a['packet'][t,indexes[name]]) for name in names});rows.append(row)
write(P36/'S012_failure_trace_layout_verified_v2.json',dict(utc=utc(),status='DIAGNOSTIC_LABELS_VERIFIED_FROM_HEADER',
      fixes_preliminary_diagnostic_labels_only=True,original_metrics_and_screen_selection_not_changed=True,
      original_preliminary_file=str(P36/'S012_previous_failure_local_trace.json'),layout_sha256=sha(D36/'native/handoff_layout.h'),
      indices={name:indexes[name] for name in names},minimum_time_s=float(b['t'][k]),minimum_speed_deg_s=float(a['x'][k,13]*180/np.pi),trace=rows))
print(json.dumps(dict(minimum_time_s=float(b['t'][k]),minimum_speed_deg_s=float(a['x'][k,13]*180/np.pi),at_nearest_outer_frame=rows[min(30,j)]),ensure_ascii=False))
