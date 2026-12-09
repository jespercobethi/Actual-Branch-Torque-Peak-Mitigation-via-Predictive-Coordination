from g2_common import *
first=read(P2/'postprocess_probe.json')
values={name:float((W2/'raw'/('post_probe_'+name+'.fld')).read_text(encoding='utf-8-sig').splitlines()[-1].strip()) for name in ['vector_one_array','scalar_components']}
mean=next(q['actual_mean_H_A_m'] for q in read(P2/'material_coupon.json')['points'] if q['temperature_C']==20 and q['imposed_B_T']==.8)
assert abs(values['vector_one_array']-values['scalar_components'])<1e-3
assert values['vector_one_array']<=mean+1
assert abs(values['vector_one_array']-mean)<.02*abs(mean)
source=ROOT/'tools/g2_field_utils.py';text=source.read_text(encoding='utf-8');old='f.EnterVector(*v)';assert text.count(old)==1
target=ROOT/'tools/g2_field_utils_v2.py';assert not target.exists();target.write_text(text.replace(old,'f.EnterVector(v)'),encoding='utf-8')
write(P2/'postprocess_probe_v2.json',dict(utc=utc(),status='PASS_VECTOR_PROJECTION_AND_NATIVE_MINIMUM',selected_method='vector_one_array',
      values=values,coupon_uniform_mean_H_A_m=mean,minimum_vs_mean_relative_spread=abs(values['vector_one_array']-mean)/abs(mean),
      first_probe_failure_preserved=True,first_probe_issue='Projection worked after array argument correction; first check compared FE minimum to mean with an unjustified0.01% tolerance',
      coupon_original2percent_constitutive_target_unchanged=True,new_helper=str(target),new_helper_sha256=sha(target),
      existing_running_solver_source_unchanged=True,no_new_field_solve=True,G1_unchanged=guard_G1()))
progress('H_PROJECTION_FIXED_WITHOUT_RESOLVING_FIELDS',minimum_H_A_m=values['vector_one_array'])
