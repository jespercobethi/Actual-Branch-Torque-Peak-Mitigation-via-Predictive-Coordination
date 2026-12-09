from pathlib import Path
root=Path(__file__).resolve().parents[1]
source=(root/'em/preflight_direct_current_rk.py').read_text(encoding='utf-8')
source=source.replace('make_geometry','build_geometry').replace('direct_current_rk_preflight','direct_current_rk_preflight_v2')
target=root/'em/preflight_direct_current_rk_v2.py'
assert not target.exists()
target.write_text(source,encoding='utf-8')
print(target)
