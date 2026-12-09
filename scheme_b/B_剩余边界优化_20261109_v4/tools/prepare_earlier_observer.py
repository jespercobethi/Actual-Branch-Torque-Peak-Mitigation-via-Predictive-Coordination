from pathlib import Path
import json,datetime
ROOT=Path(__file__).resolve().parents[1]
p=json.loads((ROOT/'config/frozen_algorithm.json').read_text(encoding='utf-8'))
for util in [.45,.50,.60,.70]:
    q=dict(p,version='B4_earlier_measured_support_activation',activation_utilization_start=util,activation_utilization_off=util-.1,
        selected_variant='blade_handoff',hypothesis='Earlier fast compensation and shaping at measured support utilization; original reserve/credit bounds and all gains remain unchanged')
    (ROOT/f'config/observer_{round(util*100):02}.json').write_text(json.dumps(q,ensure_ascii=False,indent=2),encoding='utf-8')
(ROOT/'evidence/observer_pilot_plan.json').write_text(json.dumps(dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),fixed_utilization_values=[.45,.5,.6,.7],
    cases=['S001','S005','S009','S013','V039','V067'],original_controller_binary_used=True,first_deficit_family_rejected_for_RMSE_and_speed_harm=True),indent=2),encoding='utf-8')
