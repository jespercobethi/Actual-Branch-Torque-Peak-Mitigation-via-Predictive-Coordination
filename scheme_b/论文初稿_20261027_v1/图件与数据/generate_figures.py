from pathlib import Path
import sys,csv,json
import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.font_manager import FontProperties
sys.path.insert(0,'C:/Users/xuan1/.codex/skills/nature-figure/scripts')
from audit_panel_alignment import require_matplotlib_panel_alignment

out=Path(__file__).resolve().parent;root=out.parent.parent;w4=root/'week4_20261026_v1/results'
mpl.rcParams.update({'font.family':'serif','font.serif':['Times New Roman','Arial'],'font.size':7.5,'axes.labelsize':7.5,'xtick.labelsize':7.5,
 'ytick.labelsize':7.5,'legend.fontsize':7.0,'axes.linewidth':0.6,'pdf.fonttype':42,'ps.fonttype':42,
 'svg.fonttype':'none','axes.unicode_minus':False,'savefig.facecolor':'white'})
rows=list(csv.DictReader((w4/'all_metrics.csv').open(encoding='utf-8-sig')))
records={(r['case_id'],r['variant']):r for r in rows if r['split']=='validation'}
paired=[]
for i in range(1,17):
 cid=f'F{i:03d}';b=records[(cid,'window_cost')];g=records[(cid,'govern_full')]
 paired.append({'case_id':cid,'class':int(float(b['scenario_class'])),'baseline_peak_kNm':float(b['tau_peak_Nm'])/1000,
  'govern_peak_kNm':float(g['tau_peak_Nm'])/1000,'baseline_rmse_deg':float(b['angle_rmse_deg']),'govern_rmse_deg':float(g['angle_rmse_deg'])})
assert len(paired)==16 and sum(p['class']==3 for p in paired)==4
with (out/'fig1_source.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(paired[0]));w.writeheader();w.writerows(paired)
fig,ax=plt.subplots(figsize=(3.2,3.0));fig.subplots_adjust(left=.19,right=.94,bottom=.17,top=.95)
ax.plot([30,150],[30,150],color='0.48',lw=.7,ls='--',zorder=1)
for p in paired:
 ax.scatter(p['baseline_peak_kNm'],p['govern_peak_kNm'],s=22,marker='s' if p['class']==3 else 'o',
  facecolors='#b54c37' if p['class']==3 else 'white',edgecolors='#b54c37' if p['class']==3 else '#506985',linewidths=.65,zorder=3)
ax.plot([],[],marker='o',ls='',color='#506985',mfc='white',label='Other tasks (n = 12)')
ax.plot([],[],marker='s',ls='',color='#b54c37',mfc='#b54c37',label='Heavy load (n = 4)')
ax.plot([],[],ls='--',color='0.48',lw=.7,label='Equal peak')
ax.set(xlim=(30,150),ylim=(30,150),xlabel='Window baseline peak / (kN·m)',ylabel='Governed peak / (kN·m)')
ax.set_xticks([30,60,90,120,150]);ax.set_yticks([30,60,90,120,150]);ax.tick_params(width=.6,length=2.8)
ax.legend(loc='upper left',frameon=False,handlelength=1.5,borderaxespad=.2)
fig.savefig(out/'fig1_paired_peak.pdf');fig.savefig(out/'fig1_paired_peak.svg');fig.savefig(out/'fig1_paired_peak.png',dpi=600);fig.savefig(out/'fig1_paired_peak.tiff',dpi=600,pil_kwargs={'compression':'tiff_lzw'})
plt.close(fig)

def read_timeline(v):
 with (w4/'events'/f'W003__{v}_timeline.csv').open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
a=read_timeline('window_cost');b=read_timeline('govern_full');assert len(a)==len(b)==6000
source=[]
for x,y in zip(a,b):
 assert x['time_s']==y['time_s']
 def peak(row):return max(abs(float(row[f'actual_tau{i}_Nm'])) for i in (1,2,3))/1000
 source.append({'time_s':float(x['time_s']),'baseline_tau_max_kNm':peak(x),'govern_tau_max_kNm':peak(y),
  'baseline_beta_deg':float(x['blade_angle_deg']),'govern_beta_deg':float(y['blade_angle_deg']),'reference_deg':float(x['raw_reference_deg'])})
with (out/'fig2_source.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(source[0]));w.writeheader();w.writerows(source)
t=np.array([x['time_s'] for x in source]);fig,axes=plt.subplots(2,1,figsize=(3.2,3.7),sharex=True)
fig.subplots_adjust(left=.21,right=.97,bottom=.12,top=.965,hspace=.22)
axes[0].plot(t,[x['baseline_tau_max_kNm'] for x in source],color='#365c86',lw=.8,label='Window baseline')
axes[0].plot(t,[x['govern_tau_max_kNm'] for x in source],color='#b54c37',lw=.8,label='Governed')
axes[0].axhline(80,color='0.45',lw=.65,ls=':');axes[0].set_ylim(0,150);axes[0].set_ylabel('Peak branch torque / (kN·m)')
axes[0].legend(loc='upper left',frameon=False,ncol=2,handlelength=1.3,borderaxespad=.2)
axes[0].text(.02,.76,'(a)',transform=axes[0].transAxes,fontweight='bold',va='top')
axes[1].plot(t,[x['baseline_beta_deg'] for x in source],color='#365c86',lw=.8,label='Window baseline')
axes[1].plot(t,[x['govern_beta_deg'] for x in source],color='#b54c37',lw=.8,label='Governed')
axes[1].plot(t,[x['reference_deg'] for x in source],color='0.35',lw=.7,ls='--',label='Raw reference')
axes[1].text(.02,.90,'(b)',transform=axes[1].transAxes,fontweight='bold',va='top')
axes[1].set(xlim=(0,6),ylim=(-3.4,3.2),xlabel='Time / s',ylabel='Blade angle / deg');axes[1].legend(loc='lower left',frameon=False,handlelength=1.3)
for ax in axes:ax.tick_params(width=.6,length=2.8);ax.spines['right'].set_visible(False);ax.spines['top'].set_visible(False)
require_matplotlib_panel_alignment(fig,json_out=str(out/'fig2_alignment.json'),overlay_svg=str(out/'fig2_alignment.svg'),tolerance_pt=1.5,gutter_tolerance_pt=1.5,strict=True)
fig.savefig(out/'fig2_w003_trajectory.pdf');fig.savefig(out/'fig2_w003_trajectory.svg');fig.savefig(out/'fig2_w003_trajectory.png',dpi=600);fig.savefig(out/'fig2_w003_trajectory.tiff',dpi=600,pil_kwargs={'compression':'tiff_lzw'})
plt.close(fig)
(out/'data_notes.json').write_text(json.dumps({'fig1_paired_tasks':16,'fig1_heavy_tasks':4,'fig2_source_rows':len(source),
 'fig2_sampling_s':0.001,'fig2_case_role':'observed development case','limits':'80 kN m is a study input, not a mechanical rating'},ensure_ascii=False,indent=2),encoding='utf-8')
print('FIGURES_COMPLETE 16 matched tasks; W003 timeline 6000 points')
