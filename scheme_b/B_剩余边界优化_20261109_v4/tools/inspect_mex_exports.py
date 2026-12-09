from pathlib import Path
import struct,json,hashlib
root=Path(__file__).resolve().parents[1]
def exports(path):
    data=path.read_bytes();pe=struct.unpack_from('<I',data,0x3c)[0];assert data[pe:pe+4]==b'PE\0\0'
    machine,nsec=struct.unpack_from('<HH',data,pe+4);opt_size=struct.unpack_from('<H',data,pe+20)[0];opt=pe+24;assert struct.unpack_from('<H',data,opt)[0]==0x20b
    sections=[]
    for i in range(nsec):
        base=opt+opt_size+40*i;vs,va,rs,rp=struct.unpack_from('<IIII',data,base+8);sections.append((va,max(vs,rs),rp))
    def offset(rva):
        for va,size,rp in sections:
            if va<=rva<va+size:return rp+rva-va
        raise ValueError(rva)
    def string(rva):
        begin=offset(rva);return data[begin:data.index(b'\0',begin)].decode('ascii')
    export_rva=struct.unpack_from('<I',data,opt+112)[0];table=offset(export_rva);count=struct.unpack_from('<I',data,table+24)[0];ptr=struct.unpack_from('<I',data,table+32)[0]
    names=[string(struct.unpack_from('<I',data,offset(ptr)+4*i)[0]) for i in range(count)]
    return dict(path=str(path.relative_to(root)),sha256=hashlib.sha256(data).hexdigest(),machine_hex=hex(machine),export_names=names,has_explicit_MATLAB_API_version='mexfilerequiredapiversion' in names)
if __name__=='__main__':
    paths=[root/'native/bin'/n for n in ['g1_handoff_controller_mex.mexw64','g1_handoff_current_mex.mexw64','b4_monitor_mex.mexw64']]
    paths.extend(sorted((root/'native/bin/versioned').glob('*.mexw64')))
    rows=[exports(p) for p in paths]
    output=root/('reports/mex_api_export_audit_with_versioned.json' if len(rows)>3 else 'reports/mex_api_export_audit_original.json');assert not output.exists();output.write_text(json.dumps(rows,indent=2),encoding='utf-8')
    print(json.dumps(rows,indent=2))
