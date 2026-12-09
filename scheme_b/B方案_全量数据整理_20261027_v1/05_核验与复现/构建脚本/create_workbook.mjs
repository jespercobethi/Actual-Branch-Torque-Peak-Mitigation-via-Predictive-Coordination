import fs from 'node:fs/promises';
import path from 'node:path';
import {Workbook,SpreadsheetFile} from '@oai/artifact-tool';
const out='D:/方案B：电机参数化设计与实际支路转矩峰值约束协调/B方案_全量数据整理_20261027_v1';
const data=JSON.parse(await fs.readFile(path.join(out,'_build/workbook_data.json'),'utf8'));
const wb=Workbook.create();
const font='Microsoft YaHei';
const safe=v=>typeof v==='string'&&v.startsWith('=')?"'"+v:v??null;
const col=n=>{let s='';for(;n;n=Math.floor((n-1)/26))s=String.fromCharCode(65+(n-1)%26)+s;return s;};
const overview=wb.worksheets.add('总览');
const spec=[];
function flat(name,rows,columns,widths={}){
 const sh=wb.worksheets.add(name);sh.showGridLines=false;
 const matrix=[columns.map(c=>c[0]),...rows.map(r=>columns.map(c=>safe(typeof c[1]==='function'?c[1](r):r[c[1]])))];
 const end=col(columns.length)+matrix.length;
 sh.getRange(`A1:${end}`).values=matrix;
 sh.getRange(`A1:${end}`).format.font={name:font,size:10,color:'#172B4D'};
 sh.getRange(`A1:${end}`).format.rowHeight=22;
 sh.getRange(`A1:${end}`).format.verticalAlignment='center';
 sh.getRange(`A2:${end}`).format.horizontalAlignment='left';
 sh.getRange(`A1:${col(columns.length)}1`).format={fill:'#233B5D',font:{name:font,size:10,bold:true,color:'#FFFFFF'},rowHeight:34,wrapText:true,horizontalAlignment:'center'};
 for(let j=0;j<columns.length;j++){
  const range=sh.getRange(`${col(j+1)}1:${col(j+1)}${matrix.length}`);
  range.format.columnWidth=widths[j]??20;
  if(columns[j][2]){sh.getRange(`${col(j+1)}2:${col(j+1)}${matrix.length}`).setNumberFormat(columns[j][2]);sh.getRange(`${col(j+1)}2:${col(j+1)}${matrix.length}`).format.horizontalAlignment='right';}
 }
 sh.freezePanes.freezeRows(1);sh.freezePanes.freezeColumns(Math.min(2,columns.length));
 const table=sh.tables.add(`A1:${end}`,true,`CatalogTable${spec.length+1}`);table.showFilterButton=true;
 if(name==='运行指标'){sh.getRange(`A2:A${matrix.length}`).format.wrapText=true;sh.getRange(`A2:${end}`).format.rowHeight=38;}
 if(name==='字段字典'){sh.getRange(`C2:C${matrix.length}`).format.wrapText=true;sh.getRange(`A2:${end}`).format.rowHeight=44;}
 spec.push({name,rows:rows.length,columns:columns.length});return sh;
}
flat('运行指标',data.runs,[['运行ID','run_id'],['版本','version'],['阶段','stage'],['样本','case_id'],['方法','variant'],['当时用途','role_at_run'],['当前使用边界','current_use'],['任务指纹ID','physical_task_id'],['工况类','scenario_class','0'],['对象种子','plant_seed','0'],['噪声种子','noise_seed','0'],['时长 s','Tend_s','0.0'],['实际峰值 N·m','tau_peak_Nm','0.000'],['原始角度RMSE °','angle_rmse_deg','0.000000'],['共享RMS N·m','capacity_share_rms_Nm','0.000'],['执行数值故障更新','numeric_failure_steps','0'],['候选数值故障更新','candidate_numeric_failures','0'],['旧性能失败标记','legacy_software_failure','0'],['W4实际介入更新','admitted_updates','0'],['W3总量治理更新','total_governance_steps','0'],['末端完成标记','tail_settled_observed','0'],['共同界越界峰值 N·m','common_excess_peak_Nm','0.000'],['原始MAT位置','source_mat'],['指标CSV位置','source_csv'],['归档内位置','archive_path']],{0:45,2:26,4:30,5:26,6:48,7:27,9:16,10:19,12:22,13:22,16:22,21:26,22:100,23:100,24:100});
flat('历史400轨迹',data.legacy,[['运行ID','run_id'],['任务指纹ID','physical_task_id'],['原样本','case_id'],['方法','method'],['工况类','class_id','0'],['对象种子','plant_seed','0'],['实际峰值 N·m','tau_peak_Nm','0.000'],['原始RMSE °','angle_rmse_deg','0.000000'],['使用边界','current_use'],['源MAT','source_mat'],['SHA256','sha256'],['归档内位置','archive_path']],{0:30,1:27,3:29,8:45,9:100,10:68,11:50});
flat('任务配置索引',data.tasks,[['任务指纹ID','physical_task_id'],['代表样本','representative_case'],['对象种子','plant_seed','0'],['噪声种子','noise_seed','0'],['工况类','scenario_class','0'],['时长 s','Tend_s','0.0'],['所涉版本','versions'],['执行记录总数','executions','0'],['新增执行记录','new_executions','0'],['历史执行记录','legacy_executions','0'],['物理配置SHA256','physical_config_sha256']],{0:28,2:17,3:19,6:35,10:68});
flat('版本与证据',data.versions,[['版本','version'],['本方案新增执行数','new_execution','0'],['阶段用途','role'],['结论定位','conclusion'],['必须保留的边界','caution']],{0:16,1:24,2:48,3:78,4:95});
flat('CSV数据集',data.datasets,[['文件ID','file_id'],['来源范围','scope'],['数据类别','role'],['原始行数',r=>Number(r.rows),'#,##0'],['列数',r=>Number(r.columns),'0'],['字段列表','fields'],['原文件位置','path']],{0:16,1:30,2:24,3:17,4:12,5:110,6:110});
flat('全部文件',data.files,[['文件ID','file_id'],['来源范围','source_scope'],['类别','role'],['字节数','bytes','#,##0'],['SHA256','sha256'],['当前路径','current_path'],['历史路径','historical_path'],['归档内路径','archive_path'],['关联运行ID','run_id']],{0:16,1:30,2:27,3:20,4:68,5:115,6:110,7:110,8:55});
flat('电机与文献参数',data.parameters,[['参数对象','model'],['字段','parameter'],['支路',r=>String(r.branch)],['数值',r=>typeof r.value==='number'?r.value:null,'0.000000'],['标签或缺失',r=>typeof r.value==='number'?null:String(r.value)],['单位','unit'],['证据状态','status'],['来源','source']],{0:30,1:52,2:12,3:22,4:44,5:32,6:68,7:110});
flat('字段字典',data.dictionary,[['原字段','field'],['单位','unit'],['定义与解释','definition'],['适用范围','applicability'],['核对状态','definition_status'],['出现记录数','present_rows','0'],['原空单元数','blank_cells','0'],['NaN或Inf单元数','nonfinite_cells','0'],['定义源码位置','source_location'],['缺失处理','missing_policy']],{0:52,1:24,2:105,3:34,4:38,5:16,6:16,7:22,8:105,9:100});

overview.showGridLines=false;overview.getRange('A1:F30').format.font={name:font,size:11,color:'#172B4D'};
overview.getRange('A1:F30').format.rowHeight=26;overview.getRange('A1:A30').format.columnWidth=29;overview.getRange('B1:B30').format.columnWidth=20;
overview.getRange('C1:C30').format.columnWidth=49;overview.getRange('D1:D30').format.columnWidth=62;overview.getRange('E1:F30').format.columnWidth=22;
overview.getRange('A2').values=[['B方案 · 全量数据总台账']];overview.getRange('A2').format.font={name:font,size:16,bold:true,color:'#233B5D'};
overview.getRange('A4:D4').values=[['数据分组','数量','统计单位','阅读边界']];overview.getRange('A4:D4').format={fill:'#233B5D',font:{name:font,color:'#FFFFFF',bold:true},rowHeight:30};
overview.getRange('A5:A12').values=[['第二周新增执行'],['第三周首次实现'],['第三周修复版新增执行'],['第四周新增执行'],['全部新增执行'],['历史冻结轨迹'],['配置指纹分组'],['源文件']];
const rn=data.runs.length+1;
overview.getRange('B5:B8').formulas=['W2','W3v1','W3v2','W4'].map(x=>[`=COUNTIFS('运行指标'!$B$2:$B$${rn},"${x}")`]);
overview.getRange('B9').formulas=[['=SUM(B5:B8)']];
overview.getRange('B10').formulas=[[`=COUNTA('历史400轨迹'!A2:A${data.legacy.length+1})`]];
overview.getRange('B11').formulas=[[`=COUNTA('任务配置索引'!A2:A${data.tasks.length+1})`]];
overview.getRange('B12').formulas=[[`=COUNTA('全部文件'!A2:A${data.files.length+1})`]];
overview.getRange('B5:B12').setNumberFormat('#,##0');
overview.getRange('C5:D12').values=[['轨迹执行记录','含开发和回归，按执行文件计数'],['轨迹执行记录','含数值回退失败版本，原样保留'],['轨迹执行记录','复用比较表不重复计数'],['轨迹执行记录','包含96条最终验证策略轨迹'],['轨迹执行记录','不是独立样本数'],['原S6轨迹，200组配对任务','在B中为已观察输入/开发证据'],['相同对象/任务/噪声配置分组','同组不同控制器和重复运行仍分别保留'],['原始、代码、日志、表格、报告','全量文件清单与SHA-256可追溯']];
overview.getRange('A15:D15').values=[['当前证据定位','版本','关键信息','限制']];overview.getRange('A15:D15').format={fill:'#233B5D',font:{name:font,color:'#FFFFFF',bold:true},rowHeight:30};
overview.getRange('A16:D19').values=[['当前主要实验结论','W4','原治理重载平均峰值增加10.83%','限定本假设模型及这批验证任务'],['准入修正','W4','四种guard实际介入均为0','回到窗口基线，未取得主动降峰'],['电机设计状态','W1—W4','已整理单位审计与短任务谱','没有新几何/电磁场/热额定验证'],['第一周文字更正','W2更正说明','原文件保留；按更正后的口径阅读','峰值比、过零标签和统计名称已注明边界']];
overview.getRange('A22:D22').values=[['整理日期','2026-10-27','目录已由原名称改为方案B名称','旧路径、当前路径和归档路径分栏保留']];
overview.getRange('A24:D24').values=[['数据使用说明','','Excel为关键字段检索；全指标见CSV/SQL','原始MAT完整保存在全量ZIP和原目录']];
overview.getRange('A26:D26').values=[['数值与空值','','空白表示未提供/不适用；不补零','原CSV中的NaN、Inf在CSV/SQLite保留原文本']];
overview.getRange('C5:D26').format.wrapText=true;overview.getRange('C5:D26').format.verticalAlignment='center';
overview.getRange('A16:D19').format.rowHeight=42;overview.getRange('A22:D26').format.rowHeight=35;

wb.recalculate();
let countBefore=overview.getRange('B5').values[0][0];
const runSheet=wb.worksheets.getItem('运行指标');const saved=runSheet.getRange('B2').values[0][0];runSheet.getRange('B2').values=[['TEMP_VALIDATION_ONLY']];wb.recalculate();
const changed=overview.getRange('B5').values[0][0];runSheet.getRange('B2').values=[[saved]];wb.recalculate();
if(!(countBefore===40&&changed===39&&overview.getRange('B9').values[0][0]===398))throw new Error(`Formula recalculation failed ${countBefore} ${changed}`);
const checks=await wb.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#NUM!|#NULL!',options:{useRegex:true,maxResults:20},maxChars:3000});
await fs.writeFile(path.join(out,'05_核验与复现/workbook_formula_inspect.json'),JSON.stringify(checks,null,2));
const renderDir=path.join(out,'05_核验与复现/workbook_previews');await fs.mkdir(renderDir,{recursive:true});
for(const [i,name] of ['总览',...spec.map(x=>x.name)].entries()){
 const pngPath=path.join(renderDir,`${i}_${name}.png`);
 try{await fs.access(pngPath);if(!['版本与证据','CSV数据集','全部文件'].includes(name))continue;}catch{}
 const range=name==='总览'?'A1:D26':name==='版本与证据'?'A1:E7':'A1:F9';
 const preview=await wb.render({sheetName:name,range,scale:1.25,format:'png'});
 await fs.writeFile(pngPath,new Uint8Array(await preview.arrayBuffer()));
}
const final=path.join(out,'01_总台账/B方案_全量数据总台账.xlsx');const xlsx=await SpreadsheetFile.exportXlsx(wb);await xlsx.save(final);
try{await fs.rename(final+'.inspect.ndjson',path.join(out,'_build/workbook.inspect.ndjson'));}catch(e){if(e.code!=='ENOENT')throw e;}
await fs.writeFile(path.join(out,'05_核验与复现/workbook_build_receipt.json'),JSON.stringify({file:final,sheets:[{name:'总览',rows:26},...spec],recalculation_test:{before:countBefore,mutated:changed,restored:overview.getRange('B5').values[0][0]},expected_new_runs:398,expected_legacy:400},null,2));
console.log('WORKBOOK_EXPORTED',final);

