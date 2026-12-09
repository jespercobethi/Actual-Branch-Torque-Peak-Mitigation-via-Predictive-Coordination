from pathlib import Path
import ast
root=Path(__file__).resolve().parents[1]
source=(root/'tools/prepare_predictive_velocity_v5.py').read_text(encoding='utf-8')
source=source.replace('monitor_predictions,monitor_correction','mp,md').replace('gpredv5','gpredv5b').replace('predictive_velocity_v5','predictive_velocity_v5b').replace('predictive_velocity_stage_v5','predictive_velocity_stage_v5b')
source=source.replace('guardBefore=0,guardAfter=0,guardDelta=0,guardFloor=0','guardBefore=mxGetNaN(),guardAfter=mxGetNaN(),guardDelta=0,guardFloor=mxGetNaN()')
source=source.replace("new_online_information=False", "new_online_information=False,inactive_velocity_forecast_recorded_as_unknown_not_zero=True")
ast.parse(source)
target=root/'tools/prepare_predictive_velocity_v5b_generated.py';assert not target.exists();target.write_text(source,encoding='utf-8')
exec(compile(source,str(target),'exec'),{'__file__':str(target),'__name__':'__main__'})
