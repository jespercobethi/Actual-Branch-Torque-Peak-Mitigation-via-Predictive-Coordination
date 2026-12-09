from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
text=(ROOT/'em/preflight_excitation.py').read_text(encoding='utf-8')
text=text.replace("/'excitation_binding_preflight'","/'rk3_excitation_preflight'")
text=text.replace("'EXCITATION_","'RK3_EXCITATION_").replace("startswith('EXCITATION_')","startswith('RK3_EXCITATION_')")
text=text.replace("setup.props['StopTime']='0.003s';","setup.props['TimeIntegrationMethod']='RungeKutta';r['time_integration_method_requested']='RungeKutta';setup.props['StopTime']='0.003s';")
text=text.replace("solver_budget_s=240","solver_budget_s=300").replace('>240:', '>300:')
text=text.replace('excitation_preflight_progress.json','rk3_preflight_progress.json').replace('excitation_preflight_receipt.json','rk3_preflight_receipt.json')
text=text.replace("'PASS_ACTUAL_THREE_PHASE_CURRENT_AND_GEOMETRIC_RESISTANCE_PREFLIGHT'","'PASS_RK3_CURRENT_AND_RESISTANCE_PREFLIGHT'")
(ROOT/'em/preflight_rk3.py').write_text(text,encoding='utf-8')
