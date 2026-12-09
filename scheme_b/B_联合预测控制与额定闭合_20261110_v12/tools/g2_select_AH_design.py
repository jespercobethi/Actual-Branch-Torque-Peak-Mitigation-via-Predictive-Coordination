from g2_common import *
import copy,urllib.request
risk=read(P2/'hot_boundary_preview.json');assert risk['status']=='HOT_BOUNDARY_PREVIEW_COMPLETE' and not risk['nominal_recoil_linearity_check_pass']
c=copy.deepcopy(read(D2/'motor_definition.json'));c['design_id']='H36P6_N38AH_DW465_310x180_G2_20261113_V2'
c['route']='R_proto_80A_peak_200rpm_200V_design_simulation'
c['materials']['magnet'].update(name='Arnold_Magnetics_N38AH_temperature_library',grade='N38AH',density_kg_m3=7500,
 conductivity_axial_S_m=1/(180e-8),conductivity_basis='N38AH manufacturer datasheet180 microohm cm; no reuse of N38UH anisotropic resistivity',specific_heat_J_kgK=460,
 manufacturer_datasheet='https://www.arnoldmagnetics.com/wp-content/uploads/2017/11/N38AH-151021.pdf',temperature_curve_available=True)
c['unknowns']=['Actual manufactured geometry and tolerances','Physical material batch identification','Temperature-dependent steel/loss curves beyond the named installed library','Real cooling,duty and thermal limits','Real mechanical strength and protection limits']
write(D2/'motor_definition_v2_AH.json',c)
url=c['materials']['magnet']['manufacturer_datasheet'];req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'})
with urllib.request.urlopen(req,timeout=60) as response:body=response.read()
assert body.startswith(b'%PDF');path=W2/'materials/Arnold_N38AH_datasheet.pdf';path.write_bytes(body)
source=ROOT/'tools/g2_sector_builder.py';text=source.read_text(encoding='utf-8')
text=text.replace("read(D2/'motor_definition.json')","read(D2/'motor_definition_v2_AH.json')").replace("f'N38UH_{T}C.json'","f'N38AH_{T}C.json'").replace("f'G2_N38UH_{T}_'","f'G2_N38AH_{T}_'")
text=text.replace("mat.conductivity=1/(130e-8);mat.mass_density=7600","mat.conductivity=c['materials']['magnet']['conductivity_axial_S_m'];mat.mass_density=c['materials']['magnet']['density_kg_m3']")
target=ROOT/'tools/g2_sector_builder_AH.py';assert not target.exists();target.write_text(text,encoding='utf-8')
native=(ROOT/'tools/g2_native_builder.py').read_text(encoding='utf-8').replace("read(D2/'motor_definition.json')","read(D2/'motor_definition_v2_AH.json')").replace("f'N38UH_{temperature}C.json'","f'N38AH_{temperature}C.json'").replace("f'G2_N38UH_{temperature}C_'","f'G2_N38AH_{temperature}C_'")
native=native.replace("mat.mass_density=7600;mat.conductivity=1/(130e-8)","mat.mass_density=c['materials']['magnet']['density_kg_m3'];mat.conductivity=c['materials']['magnet']['conductivity_axial_S_m']")
(ROOT/'tools/g2_native_builder_AH.py').write_text(native,encoding='utf-8')
coupon=(ROOT/'tools/g2_material_coupon.py').read_text(encoding='utf-8').replace('material_coupon','material_coupon_AH').replace('MaterialCoupon{T}C','MaterialCouponAH{T}C').replace("f'N38UH_{T}C.json'","f'N38AH_{T}C.json'").replace('G2_N38UH_','G2_N38AH_').replace('mat.mass_density=7600;mat.conductivity=1/(130e-8)','mat.mass_density=7500;mat.conductivity=1/(180e-8)')
(ROOT/'tools/g2_material_coupon_AH.py').write_text(coupon,encoding='utf-8')
write(D2/'AH_material_selection_protocol.json',dict(utc=utc(),before_AH_field_outcomes=True,new_design_id=c['design_id'],
 reason='N38UH120C80A minimum projected H falls182781.84A/m beyond the selected1% recoil-linearity boundary; use a higher coercivity design grade instead of relabelling the risk point safe',
 alternatives=read(P2/'material_grade_comparison.json')['rows'],selected='N38AH',geometry_turns_bus_and_current_unchanged=True,
 N38UH_failed_boundary_preserved=True,manufacturer_pdf=str(path),manufacturer_pdf_sha256=sha(path),
 density_and_resistivity_updated_as_a_group=True,G1_Mf_backfill=False,actual_material_batch_verified=False))
guard_G1();progress('AH_DESIGN_SELECTED_FOR_DEMAG_MARGIN',design_id=c['design_id'],old_margin_A_m=risk['minimum_recoil_linearity_margin_A_m'])
