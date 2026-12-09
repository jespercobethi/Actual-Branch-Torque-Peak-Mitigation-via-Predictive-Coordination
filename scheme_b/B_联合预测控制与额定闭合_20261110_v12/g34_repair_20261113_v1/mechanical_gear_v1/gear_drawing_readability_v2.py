"""Only move presentation text/leaders; verify the checked dimensional art stayed unchanged."""
import argparse
from pathlib import Path
import re
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from g34_common import BASE, W34, guard, read, sha, utc
from g4.g4_native_evidence_v3 import write_new


LEADER=' stroke="#527689" stroke-width="1.4"'


def art_without_annotations(s):
    return re.sub(r'<text[^>]*>[^<]*</text>\n?|<line[^>]+data-note="lead"[^>]*/>\n?','',s)


def main(folder):
    guard()
    assert folder.resolve().parent==BASE.resolve()
    sys.path.insert(0,str(W34/'_temp/gear_svg_20261119'))
    from resvg_py import svg_to_bytes, __version__
    data=read(folder/'gear_design_numeric.json')
    outputs={}
    coords={
        'front':(('驱动 1',458,115),('驱动 2',773,700),('驱动 3',142,700)),
        'section':(('随叶片转的内齿圈',99,224),),
        'tooth':()
    }
    for role,dst in [('front','G4_单叶片三驱动端视_标注版'),('section','G4_装配间隙与维修剖面_标注版'),
                     ('tooth','G4_齿形和齿根过渡_标注版')]:
        source=data['artifacts'][role]
        assert sha(source['path'])==source['sha256']
        original=Path(source['path']).read_text(encoding='utf-8')
        revised=original
        for label,x,y in coords[role]:
            expression=r'<text x="[\d.]+" y="[\d.]+" (text-anchor="middle" class="label">'+re.escape(label)+r'</text>)'
            revised,n=re.subn(expression,lambda m:f'<text x="{x:.3f}" y="{y:.3f}" '+m[1],revised)
            assert n==1
        if role=='front':
            arrows=[(458,119,458,151),(758,680,719,628),(159,680,197,628)]
            paths=''.join(f'<line x1="{x}" y1="{y}" x2="{u}" y2="{v}" data-note="lead"{LEADER} marker-end="url(#arr)"/>\n'
                          for x,y,u,v in arrows)
            assert revised.count('</svg>')==1
            revised=revised.replace('</svg>',paths+'</svg>')
        if role=='section':
            revised=revised.replace('随叶片转的内齿圈</text>','带齿内圈</text>')
            marker='<text x="99.000" y="224.000" text-anchor="middle" class="label">带齿内圈</text>'
            assert revised.count(marker)==1
            revised=revised.replace(marker,marker+'\n<text x="99.000" y="249.000" text-anchor="middle" class="small">随叶片转动</text>')
        if role=='tooth':
            assert revised.count('工作轮廓与圆弧的切点高程')==2
            revised=revised.replace('工作轮廓与圆弧的切点高程','相切点')
        assert art_without_annotations(revised)==art_without_annotations(original)
        target=folder/(dst+'.svg')
        with target.open('x',encoding='utf-8',newline='\n') as f:f.write(revised)
        png=svg_to_bytes(svg_string=revised,skip_system_fonts=True,
                         font_files=['C:/Windows/Fonts/msyh.ttc','C:/Windows/Fonts/msyhbd.ttc'],font_family='Microsoft YaHei')
        image=folder/(dst+'.png')
        with image.open('xb') as f:f.write(png)
        outputs[role]=dict(archived=source,visual_svg=dict(path=str(target),sha256=sha(target)),preview_png=dict(path=str(image),sha256=sha(image)))
    write_new(folder/'gear_visual_label_revision.json',dict(utc=utc(),source_file_sha256=sha(__file__),renderer_version=__version__,
        nominal_geometry_and_cad_unchanged=True,only_text_and_leaders_changed=True,visuals=outputs))
    print('GEAR_LABEL_REVIEW_ARTIFACTS_WRITTEN',folder,flush=True)
    guard()


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--folder',type=Path,required=True)
    main(ap.parse_args().folder)
