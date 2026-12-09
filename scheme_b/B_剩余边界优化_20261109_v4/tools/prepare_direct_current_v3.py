from pathlib import Path
root=Path(__file__).resolve().parents[1]
source=(root/'em/preflight_direct_current_rk_v2.py').read_text(encoding='utf-8')
source=source.replace("/em/direct_current_rk_preflight_v2'","/em/direct_current_rk_preflight_v3'")
source=source.replace("source=folder.parent/'excitation_binding_preflight/", "source=folder.parent/'direct_current_rk_preflight_v2/")
start=source.index("    receipt['original_boundaries']=")
end=source.index('    for name in list(app.setup_names)',start)
source=source[:start]+'''    # The actual vendor type is Winding Group, not the shorthand Winding.
    # Delete the named circuit groups through the native API on this isolated copy.
    app.oboundary.DeleteBoundaries(['PhaseA','PhaseB','PhaseC'])
    app.save_project()
    receipt['native_excitations_after_group_removal']=list(app.oboundary.GetExcitations())
    assert not any('Winding' in str(v) for v in receipt['native_excitations_after_group_removal'])
    receipt['currents']=json.loads((ROOT/'em/direct_current_rk_preflight_v2.json').read_text(encoding='utf-8'))['currents']
''' + source[end:]
source=source.replace("ROOT/'em/direct_current_rk_preflight_v2.json').write_text", "ROOT/'em/direct_current_rk_preflight_v3.json').write_text")
target=root/'em/preflight_direct_current_rk_v3.py';assert not target.exists();target.write_text(source,encoding='utf-8')
print(target)
