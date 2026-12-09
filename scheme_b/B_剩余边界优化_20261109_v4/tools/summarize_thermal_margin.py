from pathlib import Path
import csv,json,sys
ROOT=Path(__file__).resolve().parents[1];source=sys.argv[1] if len(sys.argv)>1 else 'field';folder=ROOT/'thermal'/f'fill_optimization_{source}'
rows=list(csv.DictReader((folder/'conditional_thermal_envelopes.csv').open(encoding='utf-8-sig')));summary=[]
for fill in [.4,.5,.6]:
    rr=[r for r in rows if abs(float(r['coil_region_fill'])-fill)<1e-12];nom=next(r for r in rr if float(r['cooling_multiplier'])==float(r['non_copper_loss_multiplier'])==1)
    loss=[r for r in rr if float(r['cooling_multiplier'])==1];all_worst=max(float(r['continuous80_max_C']) for r in rr)
    summary.append(dict(coil_region_fraction=fill,gross_slot_fraction=float(nom['gross_slot_fill']),copper_mass_kg=float(nom['copper_mass_kg']),phase_R20_ohm=float(nom['phase_R20_ohm']),
        nominal_continuous80_max_C=float(nom['continuous80_max_C']),nominal_margin_to_assumed120_C=120-float(nom['continuous80_max_C']),periodic_max_C=float(nom['periodic_max_C']),
        worst_under20percent_non_copper_loss_increase_at_nominal_cooling_C=max(float(r['continuous80_max_C']) for r in loss),
        assumed120_pass_for_all_declared_loss_multipliers_at_nominal_cooling=all(float(r['continuous80_max_C'])<=120 for r in loss),
        worst_under_all_declared_cooling_and_loss_scenarios_C=all_worst,assumed120_pass_under_all_cooling_and_loss_cases=all_worst<=120))
report=dict(status='CONDITIONAL_TEMPERATURE_MARGIN_AND_COPPER_COST_COMPARISON',source=source,designs=summary,
    interpretation='Nominal feasibility is separate from margin under named uncertainty. Cooling/material limits are assumptions, not measured safety limits. Coil-region copper fraction is not gross-slot fraction.',
    conservative_current_envelope_capped_at_mapped80A=True,actual_rated_current_identified=False)
(folder/'thermal_margin_summary.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report,indent=2))
