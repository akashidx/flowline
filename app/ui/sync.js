window.SiteSync=async (handoff=null)=>{
 const original=source,sim=meta,t=tr,format=(v,d=3)=>v==null?'—':v.toLocaleString('en-US',{maximumFractionDigits:d});
 const units=model.rows('MAP').find(r=>r[0].toUpperCase()==='UNITS')?.[1]?.toUpperCase();
 const known=['METERS','FEET'].includes(units);
 const prompt=handoff?'<p><b>ModelSite.json · '+esc(handoff.key)+'</b></p><p>'+t('只回填交接包出图时使用的不透水率，不替换场地、管网、降雨或设施。请确认来源可信。','Use only the imperviousness values applied at export. The loaded site, network, rain and LID stay in place. Confirm that you trust this package.')+'</p>'+(handoff.sourceOK?'':'<p>'+t('尚未核对原始场地文件。','Original site file not checked.')+'</p>'):'';
 const opt=await modal(t('同步已有汇水区','Synchronize existing catchments'),`<div class="pfx">${prompt}<div ${handoff?'hidden':''}><p>${t('用于反复调整同一场地。按原始标识和边界核对，只读取三维文件里明确设置的不透水率。保留现有排水管网、降雨、设施和注释。','For iterations on a matching site. Checks identifiers and boundaries. Uses only explicit source values. Existing drainage, rainfall, LID and comments stay in place.')}</p>
 <p>${t('右侧用于新建工程的试填值不会写回。若修改过 Blender 或 SketchUp，请先保存模型并重新载入场地。','Values entered for new projects are ignored. Save and reload the source site after editing in Blender or SketchUp.')}</p></div>
 ${known?`<p>XY　/　${units}</p>`:`<label>${t('确认原 INP 的平面坐标单位','Confirm INP map units')}<select id="syncunits"><option value="">${t('请选择','Choose…')}</option><option value="METERS">${t('米','Metres')}</option><option value="FEET">${t('英尺','Feet')}</option></select></label>`}
 <div ${handoff?'hidden':''}><label><span>${t('同时建议坡度变化（按三维地表估算）','Also suggest slopes from the 3D geometry')}</span><input id="syncslope" type="checkbox"></label></div></div>`,t('核对分区','Review changes'));
 if(!opt||original!==source||running)return;
 const args={text:original,slope:$('#syncslope').checked,map_units:known?null:$('#syncunits').value};
 if(!known&&!args.map_units){toast(t('请确认 INP 平面单位','Confirm map units'),true);return}
 const draft=handoff?await api('handoff',{op:'plan',token:handoff.token,...args}):await api('syncSitePreview',args);
 if(original!==source||running)return;
 const canPin=sim?.job&&!runData?.external&&draft.changes;
 const change=(a,b)=>a===b?format(a):`${format(a)} <span>→</span> <strong>${format(b)}</strong>`;
 const page=`<div class="pfx">
 <div class="sync-count"><span>${t('可同步','Changed')}　<b>${draft.changes}</b></span><span>${t('无变化','Unchanged')}　<b>${draft.unchanged}</b></span><span>${t('需核对','Blocked')}　<b>${draft.blocked}</b></span></div>
 <div class="pf-rows sync-table" data-sync-guide="${handoff?'package':'site'}"><table><thead><tr><th><input id="syncall" type="checkbox" checked aria-label="${t('全选可用项','Select valid changes')}"></th><th>${t('分区 / 来源','Zone / source')}</th><th>${t('不透水率 %','Impervious %')}</th>${args.slope?`<th>${t('坡度 %','Slope %')}</th>`:''}<th>${t('投影 m²','Area m²')}</th></tr></thead><tbody>
 ${draft.rows.map((row,i)=>`<tr class="${row.status==='blocked'?'sync-muted':''}"><td><input data-synci="${i}" type="checkbox" ${row.status==='change'?'checked':'disabled'}></td><td>${esc(row.id||'—')} / ${esc(cleanSiteName(row.name||'—'))}</td><td>${change(row.before?.imperv,row.after?.imperv)}</td>${args.slope?`<td>${change(row.before?.slope,row.after?.slope)}</td>`:''}<td>${format(row.areaM2,1)}</td></tr>${row.status==='blocked'?`<tr><td></td><td colspan="4" class="sync-msg">${esc(row[lang]||row.en||row.code)}</td></tr>`:''}`).join('')}
 </tbody></table></div>
 <p>${t('仅替换勾选区的建议参数。应用后可撤销，建议另存为新方案再运行。','Applies checked changes only. Undo is available. Save As before rerunning.')}</p>
 ${canPin?`<label>${t('锁定当前模拟为基准','Pin current run as baseline')}<input id="syncpin" type="checkbox" checked></label>`:''}</div>`;
 const done=modal(t('核对分区同步','Review site changes'),page,draft.changes?t('应用所选修改','Apply selection'):t('关闭','Close'),!!draft.changes);
 const picks=Array.from(document.querySelectorAll('[data-synci]:not(:disabled)'));
 const refresh=()=>{if(picks.length)$('#ok').disabled=!picks.some(c=>c.checked);$('#syncall').indeterminate=picks.some(c=>c.checked)&&picks.some(c=>!c.checked);$('#syncall').checked=!!picks.length&&picks.every(c=>c.checked)};
 $('#syncall').onchange=e=>{picks.forEach(c=>c.checked=e.target.checked);refresh()};
 picks.forEach(c=>c.onchange=refresh);refresh();
 if(!await done||!picks.length||original!==source||running)return;
 const ids=picks.filter(c=>c.checked).map(c=>draft.rows[+c.dataset.synci].id);
 if(!ids.length)return;
 const update=handoff?await api('handoff',{op:'apply',...args,token:handoff.token,planToken:draft.token,ids}):await api('syncSiteApply',{...args,token:draft.token,ids});
 if(sim&&canPin&&$('#syncpin').checked&&sim===meta)await Compare.keepCurrent(meta,runData.report,api,t('同步前','Before sync'),t);
 if(source===original&&!running){edit(update,true);toast(t('已同步 '+ids.length+' 区，请复核并另存','Updated '+ids.length+' zones. Check and save a copy.'))}
};
