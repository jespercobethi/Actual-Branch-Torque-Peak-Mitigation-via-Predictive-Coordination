"""Independent rawCSV/native-axis/H-file verification of old completed points.

Never opens or changes an old AEDT project, result, CSV, log or report.
"""
import csv
import hashlib
import math
from pathlib import Path
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from g34_common import ROOT,R34,E34,read,write,sha,guard,event,utc
HERE=Path(__file__).resolve().parent


def digest(values):return hashlib.sha256(np.asarray(values,dtype='<f8').tobytes()).hexdigest()


def main():
    guard();axis=read(ROOT/'g2_em_repair_20261113_v1/frozen_dq_axis_AH.json')['axis_d'];phi=math.atan2(axis[1],axis[0])
    report=dict(utc=utc(),status='RUNNING',groups=[],validated_rows=[],G4_pass=False)
    for T in [20,120]:
        source=R34/f'g4_ref_T{T}_map_v1_partial.json';old=read(source);assert len(old['points'])==171
        groups=[]
        for index,row in enumerate(old['points']):
            project=Path(row['native_project']);wave=project.parent/row['setup']/'native_waveforms.csv'
            with wave.open(encoding='utf-8-sig',newline='') as stream:records=list(csv.DictReader(stream))
            assert len(records)==2
            times=np.array([float(r['time_s']) for r in records]);assert np.max(abs(times-[0,.000125]))<1e-12
            for a in row['native_axes']:
                values=np.array([float(r[a['quantity']]) for r in records]);assert np.all(np.isfinite(values))
                assert digest(times)==a['native_axis_sha256'] and digest(values)==a['native_values_sha256'],(T,index,a['quantity'])
            position=next(a['quantity'] for a in row['native_axes'] if a['quantity'].endswith('.Position'))
            theta=phi+3*np.array([float(r[position]) for r in records])
            def transform(kind):
                x=np.array([[float(r[f'{kind}(Phase{ph})']) for r in records] for ph in 'ABC'])
                alpha=2/3*(x[0]-.5*x[1]-.5*x[2]);beta=(x[1]-x[2])/math.sqrt(3)
                return np.column_stack([alpha*np.cos(theta)+beta*np.sin(theta),-alpha*np.sin(theta)+beta*np.cos(theta)])
            current=transform('InputCurrent');flux=transform('FluxLinkage')
            assert np.max(abs(current[:,0]-row['id_A']))<1e-3 and np.max(abs(current[:,1]-row['iq_A']))<1e-3
            assert np.max(abs(flux-np.asarray(row['lambda_dq_Wb'])))<1e-12
            assert np.max(abs(current-np.asarray(row['current_dq_A'])))<1e-12
            H=row['saved_snapshot_H_sufficient_bound']
            for bound in H['rows']:
                assert sha(bound['field_file'])==bound['sha256']
                value=float(Path(bound['field_file']).read_text(encoding='utf-8-sig').splitlines()[-1].strip())
                assert abs(value-bound['max_H_norm_A_m'])<=1e-8
                assert abs((-value-bound['recoil_linearity_boundary_A_m'])-bound['sufficient_margin_A_m'])<=1e-8
            checked=dict(source_report=str(source),source_row_index=index,temperature_C=T,id_A=row['id_A'],iq_A=row['iq_A'],
                         angle_deg=row['angle_deg'],waveform_csv=str(wave),waveform_sha256=sha(wave),
                         original_native_axis_and_value_hashes_exact=True,independent_dq_transform_exact=True,
                         H_files_unchanged=True,old_row=row)
            groups.append(checked);report['validated_rows'].append(checked)
        report['groups'].append(dict(T_C=T,source=str(source),source_sha256=sha(source),points=len(groups),
                                    native_project=str(project),native_project_sha256=sha(project)))
    report.update(status='PASS342_OLD_POINTS_RAW_NATIVE_AXES_DQ_AND_H_HASHES',completed=len(report['validated_rows']),
                  old_files_modified=False,new_statistical_units=0)
    out=R34/'g4_validated_reuse_v2.json';assert not out.exists();write(out,report);guard()
    event('g4_reuse','VALIDATED',completed=report['completed'],report=str(out))

if __name__=='__main__':main()
