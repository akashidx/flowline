/* In-process desktop design study. The current drawing stays untouched until a user adopts a copy. */
window.AutoDesign=(()=>{
 let active=null,opening=false,working=false;
 const q=id=>document.getElementById('ad'+id),action=(id,label,cls='',ic='')=>'<button type="button" class="ad-button '+cls+'" id="ad'+id+'">'+(ic?icon(ic):'')+label+'</button>';
 const fmt=(v,places=2)=>v==null||!Number.isFinite(+v)?'—':Number(v).toLocaleString('en-US',{minimumFractionDigits:places,maximumFractionDigits:places});
 const safeMsg=e=>{const s=String(e?.message||e),i=s.indexOf(' / ');return i<0?s:lang==='en'?s.slice(i+3):s.slice(0,i)};
 const units=u=>({LPS:'L/s',CMS:'m³/s',MLD:'ML/d',CFS:'ft³/s',MGD:'MGD',GPM:'GPM'}[u]||u);
 async function open(siteSeed=null){
   const t=tr,dlg=$('#dialog');
   if(working||opening||dlg.open||running)return;
   if($('#applyProps')?.classList.contains('pending'))$('#applyProps').click();
   document.activeElement?.blur();cart.stop();
   const original=source;
   const send=(op,extra={})=>api('concept',{op,text:original,...extra});
   opening=true;
   let init;
   try{init=await send('inspect')}
   catch(e){
     if(!dlg.open){
        const help=await modal(t('自动设计需要场地与降雨','Prepare the site and rainfall'),
          '<p>'+esc(safeMsg(e))+'</p><p>'+t('从「场地模型」导入带分区的模型，确认地图使用米或英尺，并将降雨写入工程。也可以在「项目」菜单打开溪畔社区示例。','Import catchments in 3D site. Set map units to metres or feet and embed the rain series. Or open the Brookside example under Project.')+'</p>',t('前往场地模型','Go to 3D site'));
        if(help)navigate('site')
     }
     return
   }finally{opening=false}
   if(source!==original||dlg.open||running)return;
   const cap=init.capacity,rg=init.rg,rows=cap.zones,byId=new Map(rows.map(r=>[r.id,r])),garden=new Map((rg?.zones||[]).map(r=>[r.id,r]));
   const fresh=siteSeed&&siteSeed.text===original&&Array.isArray(siteSeed.protected);
   if(fresh||!active||active.text!==original){
     const initial=Math.max(.01,Math.min(cap.area_m2*.03,cap.eligible_m2||cap.area_m2*.03));
     const scale=10**Math.max(-2,Math.floor(Math.log10(initial))-(initial<100?1:0));
     active={text:original,budget:+(Math.floor(initial/scale+1.e-8)*scale).toFixed(2),locked:new Set(),caps:new Map(),
        trials:8,setback:1,piece:0,peak:0,volume:0,avoid:[],zone:rows[0].id,dep:true,rg:!!rg,mix:false,sweep:init.grid?{grid:init.grid.length}:null,proof:null,current:0,psd:true};
   }
   if(fresh){
     active.locked=new Set(siteSeed.protected.filter(id=>byId.has(id)));
     active.mix=!!rg&&rows.length-active.locked.size>=2;
     active.budget=siteSeed.budget;
     active.zone=rows.find(r=>!active.locked.has(r.id))?.id||rows[0].id;
     active.names=siteSeed.names;
     if(siteSeed.lesson){
       active.caps.set('S4',140);
       active.piece=50
     }
   }
   const state=active,volumeOnly=init.daily||init.coarse;
   let view,plot,revised=null,panel='edit',picked=null,hold=false,after=null,timer;
   const option=()=>state.proof?.options[state.current];
   const role=k=>({peak:t('削峰优先','Peak reduction'),volume:t('减量优先','Volume reduction'),balanced:t('综合平衡','Balanced'),least_area:t('少占地','Small footprint'),alternative:t('备选布局','Other layout')})[k];
   const kind=k=>k==='mixed'?t('组合改造','Combined'):k==='rg'?t('雨水花园','Rain garden'):t('去硬化','Depaving');
   const entry=(id,label,value,suffix,min=0,max='')=>'<label class="ad-field"><span>'+label+'</span><div><input type="number" id="ad'+id+'" value="'+value+'" min="'+min+'" '+(max!==''?'max="'+max+'" ':'')+'step="any"><small>'+suffix+'</small></div></label>';
   const check=(id,label,on,off=false)=>'<label class="ad-check"><input type="checkbox" id="ad'+id+'" '+(off?'disabled ':'')+(on?'checked':'')+'>'+label+'</label>';
   const dialog=modal(t('自动设计','Auto design'),'<div id="adBody"></div><div id="adNote" role="status" hidden></div>',t('关闭','Close'),false);
   dlg.classList.add('ad-dialog');
   const top=dlg.querySelector('h2'),footer=dlg.querySelector('.actions');
   top.insertAdjacentHTML('afterbegin',icon('leaf'));top.insertAdjacentHTML('beforeend','<small title="'+esc(name)+'">'+esc(name)+'</small><span id="adStatus"></span>');
   footer.insertAdjacentHTML('afterbegin','<div id="adFooter"></div>');
   const body=q('Body');
   const info=(msg='',warning=false)=>{q('Note').textContent=msg;q('Note').hidden=!msg;q('Note').classList.toggle('ad-warn',warning)};
   const no=(msg)=>info(safeMsg(msg),true);
   const update=()=>{
     const out=panel==='result',m=option();
     view?.update({rings:init.rings,active:out?picked:state.zone,protected:Array.from(state.locked),
         layout:out?(revised||m?.layout):null,byMethod:out&&state.proof?.options.some(o=>o.score.kind==='mixed'),mode:out?'result':'edit',avoid:state.avoid,setback_m:state.setback})
   };
   function mount(){
     view=ConceptMap(q('Map'),lang,id=>{
        if(hold)return;
        if(panel==='edit'){if(!validCap()){update();return}state.zone=id;setZone();q('Area').scrollIntoView({block:'nearest'})}
        else{picked=id;locate()}
        update()
     },zones=>{if(!hold&&panel==='edit'){state.avoid=zones;update();describe()}},()=>info());
     update()
   }
   function dispose(){
     plot?.dispose();view?.dispose();plot=view=null;
     body.replaceChildren();q('Footer').replaceChildren();info()
   }
   const block=busy=>{
     hold=working=busy;
     body.inert=busy;$('#ok').disabled=busy;
     q('Footer').querySelectorAll('button,input').forEach(e=>e.disabled=busy);
   };
   const oldCancel=dlg.oncancel;
   dlg.oncancel=e=>{
     if(hold||view?.cancelDrawing())return e.preventDefault();
     if(q('No')){e.preventDefault();q('No').click();return}
     oldCancel(e)
   };
   function validCap(){
     const field=q('Cap');
     if(field.disabled||field.reportValidity())return true;
     field.focus();
     no(t('请先修正当前分区的面积上限，或留空取消限额。','Correct the current area cap or clear it to remove the limit.'));
     return false
   }
   const storms=()=>StormSweep.extra(state.sweep);
   function reviewStorm(){
      if(!state.proof?.storms||hold)return;
      const ticket=state.proof.ticket;
      StormSweep.inspect(state.proof,state.current,choose,saveSet,kind,units,trigger=>window.PlacementDetail({
        count:1,t,fmt,action,trigger,stormBoard:true,op:()=>send('stormBoard',{ticket,lang})
      }))
   }
   function optionsPage(){
     dispose();panel='edit';
     q('Status').textContent=t('01　设定条件','01　Constraints');
     body.innerHTML=`<div class="ad-left">
       <div class="ad-map-title"><b>${t('选定可改造范围','Choose editable areas')}</b><span>${rows.length} ${t('个汇水区','catchments')}　/　${fmt(cap.area_m2/10000)} ha</span></div>
       <div id="adMap"></div>
       <div id="adArea">
         <div class="ad-zone-tools"><label>${t('选中分区','Catchment')}<select id="adZone">${rows.map(r=>'<option value="'+esc(r.id)+'">'+esc(r.id)+(state.names?.[r.id]?' · '+esc(state.names[r.id]):'')+'</option>').join('')}</select></label>
         ${check('Lock',t('禁止改造','Protect zone'),false)}
         <label>${t('分区上限','Zone cap')}<input type="number" id="adCap" min="0" step="any" placeholder="${t('不限','No cap')}"> m²</label></div>
         <div id="adZoneDetails"></div>
       </div>
     </div><aside class="ad-panel">
       <div class="ad-open"><small>FLOWLINE　/　SWMM 5.1</small><b>${t('生成改造方案','Generate alternatives')}</b>
       <span>${t('同一场雨逐案复算，比较削峰、减量和占地。','Test peak flow, volume and footprint under the same storm.')}</span></div>
       <div class="ad-config">
        <div class="ad-fields">${entry('Budget',t('改造总上限','Area limit'),state.budget,'m²',.01)}${entry('Margin',t('边界退距','Setback'),state.setback,'m')}</div>
        <div><b>${t('可选措施','Measures')}</b><div class="ad-kind">${check('Dep',kind('deseal'),state.dep)}${check('Garden',kind('rg'),state.rg, !rg)}${check('Mix',t('组合试算','Combine'),state.mix,!state.dep||!state.rg)}</div>
        ${rg?'':'<p class="ad-fine">'+esc(safeMsg(init.rg_error))+'</p>'}</div>
        <div class="ad-goals"><b>${t('最低削减率','Minimum reductions')}</b>
        <div class="ad-fields">${entry('Peak',t('径流峰值','Peak runoff'),state.peak,'%',0,100)}${entry('Volume',t('径流总量','Runoff volume'),state.volume,'%',0,100)}</div></div>
        <div class="ad-fields">${entry('Piece',t('单块最小面积','Min. footprint'),state.piece,'m²')}<label class="ad-field"><span>${t('每类最多试算','Trials per measure')}</span><select id="adTrials" style="height:42px;width:100%;font-size:14px">${[4,8,16,32].map(n=>'<option>'+n+'</option>').join('')}</select></label></div>
        <p id="adCapacity"></p>
        <details><summary>${t('计算假设与限制','Assumptions and limits')}</summary><p>${t('单块指图上每块连续改造范围，0 表示不设下限。小于下限的布局在试算前排除。模型单元可以共用一块用地，施工宽度、入口及维护通道要另查。','Minimum area applies to each mapped footprint before simulation. Zero disables it. A footprint can contain multiple units. Check width, inlets and access separately.')}</p><p>${t('组合试算在不同分区分别布置两类措施，各占本案面积至少 5%（搜索条件）。去硬化将既有硬化面积折为透水面，扣除已有设施。雨水花园按混合地表比例占地，示例土层厚 500 mm、饱和导水率 15 mm/h、表面蓄水 150 mm。每区不超过 5%，每单元不超过 150 m²，按最多 10 倍汇水面积且不超过 60% 的不透水面接入。','Combined trials assign the measures to separate zones, each using at least 5% of total work area (search setting). Depaving excludes existing facilities. Rain gardens assume mixed cover, 500 mm soil, 15 mm/h saturated conductivity and 150 mm storage. Up to 5% of each zone and 150 m² per unit, serving up to 10 times the footprint and 60% of impervious land.')}</p>
        <p>${t('平面位置是概念选址，模型按分区汇总。请排除屋顶、管线、禁建地，检查坡度、土壤、出路及地下水。结果只比较本次试算，不承诺全局最优。','Footprints are conceptual. SWMM models catchment totals. Exclude roofs, services and restricted land. Verify grades, soil, drainage and groundwater. Choices are limited to the trials run.')}</p></details>
       </div>
     </aside>`;
     q('Footer').innerHTML='<span class="ad-footnote">'+t('点选地块可保护或限额。先核对屋面、管线和禁建区。','Select a zone to limit work. Check roofs, utilities and exclusions.')+'</span>'+action('Storm',storms()?t('已选 ','Using ')+(storms()+1)+t(' 场雨',' storms'):t('多场校核','Storms'),storms()?'ss-live':'')+action('Start',t('开始计算','Start search'),'ad-primary','play');
     q('Storm').onclick=()=>init.grid?HourSet.review(init.grid,state,optionsPage):StormSweep.configure(init.rain,init.rain_error,state,send,optionsPage,safeMsg);
     if(storms()){
       body.querySelector('.ad-open span').textContent=(storms()+1)+t(' 场降雨分别核算现状和候选。以最弱表现比较。',' storms. Recompute each reference and trial. Rank worst-case performance.');
     }
     if(init.grid)body.querySelector('.ad-open span').textContent=storms()?
        t('格点降雨各用原日期。点击“已选”核对时窗。小时值不能还原短时峰值。','Grid events use original dates. Review windows below. Hourly inputs smooth peaks.'):
        t('只用第一场格点雨。点击“多场校核”可恢复原时窗。','First grid storm only. Click Storms to restore all dates.');
     if(volumeOnly){
        q('Peak').disabled=true;q('Peak').value='';q('Peak').placeholder='—';state.peak=0;
        body.querySelector('.ad-open span').textContent=init.daily?t('日雨量仅比较地表径流总量和占地。','Daily rain supports volume and area only.'):t('报告间隔超过雨量间隔，仅比较总量和占地。','Reports are coarser than rainfall. Volume and area only.');
     }
     q('Trials').value=state.trials;
     q('Zone').onchange=e=>{if(!validCap()){e.target.value=state.zone;return}state.zone=e.target.value;setZone();update()};
     q('Lock').onchange=e=>{if(!validCap()){e.target.checked=state.locked.has(state.zone);return}const id=state.zone;e.target.checked?state.locked.add(id):state.locked.delete(id);setZone();update()};
     q('Cap').oninput=e=>{
        if(!e.target.checkValidity())return;
        info();
        const id=state.zone;if(e.target.value==='')state.caps.delete(id);else state.caps.set(id,+e.target.value);
        describe()
     };
     for(const [id,key] of Object.entries({Budget:'budget',Margin:'setback',Piece:'piece',Peak:'peak',Volume:'volume',Trials:'trials',Dep:'dep',Garden:'rg',Mix:'mix'})){
       q(id).oninput=e=>{
         const el=e.target;if(el.type==='number'&&(!el.checkValidity()||el.value===''))return;
         state[key]=el.type==='checkbox'?el.checked:+el.value;
         if(!q('Note').hidden&&q('Note').classList.contains('ad-warn'))info();
         q('Mix').disabled=!state.dep||!state.rg;
         if(q('Mix').disabled)state.mix=q('Mix').checked=false;
         describe();if(id==='Margin')update();
       }
     }
     q('Start').onclick=begin;
     setZone();mount();
   }
   function setZone(){
     const id=state.zone,locked=state.locked.has(id),r=byId.get(id);
     if(!r)return;
     q('Zone').value=id;q('Lock').checked=locked;q('Cap').disabled=locked;q('Cap').value=state.caps.get(id)??'';
     q('Cap').max=r.model_m2;
     const n=garden.get(id);
     q('ZoneDetails').innerHTML=[
       [t('面积','Area'),fmt(r.model_m2)+' m²'],[t('原不透水率','Impervious'),fmt(r.before,1)+'%'],
       [t('可去硬化','Depaving limit'),fmt(r.available_m2)+' m²'],
       [t('雨水花园上限','Garden limit'),n?fmt(n.available_m2)+' m²':'—']
     ].map(([label,v])=>'<div><span>'+label+'</span><strong>'+v+'</strong></div>').join('');
     describe()
   }
   function describe(){
     const total=zoneList=>zoneList.reduce((sum,r)=>sum+(state.locked.has(r.id)||!Object.hasOwn(init.rings,r.id)?0:Math.min(r.available_m2,state.caps.get(r.id)??Infinity)),0);
     const a=state.dep?total(rows):0,b=state.rg&&rg?total(rg.zones):0;
     const line=t('已保护 ','Protected ')+state.locked.size+' / '+rows.length+t(' 区　·　禁改范围 ',' zones　·　Exclusions ')+state.avoid.length;
     const land=Math.min(state.mix?total(rows.map(r=>({...r,available_m2:Math.max(r.available_m2,garden.get(r.id)?.available_m2||0)}))):Math.max(a,b),state.budget);
     q('Capacity').textContent=line+'\n'+t('退界与避让前最多 ','Before setbacks, up to ')+fmt(land)+' m²';
     q('Area').classList.toggle('ad-locked',state.locked.has(state.zone));
   }
   function validate(){
     if(q('Map').querySelector('[data-cm=done]:not([hidden])'))throw Error(t('请先完成禁改区绘制，或取消本次绘制。','Finish or cancel the exclusion polygon before searching.'));
     for(const id of ['Budget','Margin','Piece','Peak','Volume','Cap']){
       const el=q(id);
       if(el.disabled)continue;
       if(!el.reportValidity()||(!el.value&&id!=='Cap')){
         el.focus();throw Error(t('请检查数字及其取值范围。','Check each number and its permitted range.'))
       }
     }
     if(state.piece>state.budget)throw Error(t('单块最小面积大于改造总上限。','Minimum footprint exceeds the area limit.'));
     if(!state.dep&&!state.rg)throw Error(t('请至少选择一种措施。','Choose at least one measure.'))
   }
   async function begin(){
     if(hold)return;
     try{validate()}catch(e){no(e);return}
     block(true);state.proof=null;state.current=0;info();
     let cancelled=false;
     const html=q('Footer');
     html.insertAdjacentHTML('afterbegin','<div id="adProgress" role="status"></div>'+action('Stop',t('停止','Stop'),'','square'));
     q('Stop').onclick=async()=>{
       cancelled=true;q('Stop').disabled=true;q('Progress').textContent=t('正在停止…','Stopping…');
       try{await api('concept',{op:'cancel'})}catch(e){no(e)}
     };
     const updateProgress=async()=>{
       try{
         const r=await api('concept',{op:'progress'});
         if(!cancelled&&q('Progress')){
            const ready=r.stage==='compute'||r.stage==='placement';
            q('Progress').textContent=r.stage==='storms'?t('换雨复算 ','Rechecking ')+r.event+' / '+r.events+'　·　'+(r.done+1)+' / '+r.total:ready?(r.stage==='compute'?t('SWMM 复算','SWMM run'):t('核对选址','Placing'))+'　'+(r.done+1)+' / '+r.total:r.stage==='combining'?t('正在组合措施…','Combining measures…'):t('正在核算现状…','Computing reference…')
         }
       }catch{}
     };
     q('Progress').textContent=t('正在核算现状…','Computing reference…');
     html.classList.add('ad-searching');timer=setInterval(updateProgress,420);
     try{
       const r=await send('run',{budget:state.budget,protected:Array.from(state.locked),caps:Object.fromEntries(state.caps),
          kinds:[...(state.dep?['deseal']:[]),...(state.rg?['rg']:[]),...(state.mix&&state.dep&&state.rg?['mixed']:[])],trials:state.trials,setback:state.setback,avoid:state.avoid,minPiece:state.piece,
          goal:{peak_pct:state.peak,volume_pct:state.volume},sweep:state.sweep});
       if(cancelled||r.cancelled){info(t('已停止。原场地与结果已保留。','Stopped. The original site and results are intact.'));return}
       state.proof=r;
       if(r.options.length)resultPage();else emptyPage();
       if(r.storms)queueMicrotask(reviewStorm)
     }catch(e){no(e)}
     finally{
       clearInterval(timer);html.classList.remove('ad-searching');
       q('Progress')?.remove();q('Stop')?.remove();block(false)
     }
   }
   function reason(key){
     return ({
       no_rain:t('没有检测到可比较的降雨。请检查雨量计、模拟日期和报告间隔。','No comparable rainfall. Check rain gages, dates and report step.'),
       no_resolved_gain:t('没有明确改善。请核对现状径流、面积和报告精度。','No clear improvement. Check runoff, area and report precision.'),
       all_protected:t('所有分区均已保护。请允许至少一个分区改造。','All zones are protected. Unlock an eligible area.'),
       small_patch:t('有改造块小于单块最小面积。请复核面积要求和场地范围。','Footprints fall below the minimum. Check area requirements and site limits.'),
       no_space:t('候选范围无法完整落位。请检查退界、禁改区和分区面积。','Footprints do not fit. Check the setback, exclusions and mapped area.'),
       sweep_unmet:t('未在全部降雨下满足条件。','No candidate passed every storm.'),target_unmet:t('这批试算未达到最低削减率。可扩大实施范围或调整目标。','These trials missed the targets. Consider more land or revised targets.'),
       unavailable:t('选定的措施在本工程中不可用。','The selected measures are unavailable for this model.'),
       flooding:t('备选方案增加了报告时刻的溢流。请核对排水系统。','The trials increased flooding at report times. Review the drainage system.'),
       screened_out:t('本批候选未通过选址或结果核查。','None passed placement and simulation checks.'),
       no_eligible_area:t('没有符合条件的面积。请核对分区限额和原地表。','No eligible land. Review zone limits and existing surfaces.'),
       compute:t('计算未完成','Run failed'),placement:t('未能落位','Placement failed'),metrics:t('无法核对结果','Unverified results'),
       target:t('未达目标','Below target'),worse:t('径流指标变差','Worse runoff'),dominated_or_equivalent:t('有更优或相近组合','Dominated or equivalent')
     })[key]||t('未找到可推荐的方案。','No recommendation found.')
   }
   function exclusions(){
      const p=state.proof,codes=new Map();
      for(const row of [...p.rejected,...p.selection.excluded]){
        const k=row.reason;codes.set(k,(codes.get(k)||0)+1)
      }
      return '<div class="ad-exclusions">'+
         p.skipped.map(r=>'<p>'+kind(r.kind)+'　'+esc(safeMsg(r.reason))+'</p>').join('')+
         Array.from(codes,([k,n])=>'<p>'+n+'　'+esc(reason(k))+'</p>').join('')+
         Array.from(new Set(p.rejected.filter(v=>v.detail).map(v=>safeMsg(v.detail)))).slice(0,3).map(v=>'<p>'+esc(v)+'</p>').join('')+'</div>';
   }
   function emptyPage(){
      const p=state.proof;
      optionsPage();
      q('Status').textContent=t('保留现状','Retain reference');
      q('Area').insertAdjacentHTML('beforebegin','<div id="adEmpty" role="alert"><b>'+t('保留现状','Retain reference')+'　·　'+p.computed+' / '+p.generated+'</b><span>'+esc(reason(p.outcome))+'</span>'+
        (p.rejected.length||p.skipped.length?'<details><summary>'+t('排除原因','Exclusions')+'</summary>'+exclusions()+'</details>':'')+'</div>')
      if(p.storms){
        q('Empty').insertAdjacentHTML('beforeend',action('ReviewStorm',t('查看本次诊断','View last check')));
        q('ReviewStorm').onclick=reviewStorm
      }
   }
   function locate(){
     const row=option().score.plan.rows.find(r=>r.id===picked);
     const hint=q('Location');if(!hint)return;
     const hasGarden=row&&(row.method||option().score.kind)==='rg'&&!state.proof.volume_only
     if(q('Inflow'))q('Inflow').hidden=!hasGarden||!!revised
     if(q('Move')){
        q('Move').title=revised?t('调整原选案。若要保留改图，请在调整窗口读回副本。','Starts at the original. Read a copy in the move window to keep the edit.'):''
        q('Move').innerHTML=icon('map')+(revised?t('调整原案','Edit original'):t('调整位置','Move footprint'))
     }
     hint.textContent=picked+'　'+(row?kind(row.method||option().score.kind)+'　'+fmt(row.area_m2)+' m²':state.locked.has(picked)?t('禁改区','Protected'):t('未改造','Unchanged'));
   }
   function choose(id){
     const j=state.proof.options.findIndex(u=>u.score.id===id);
     if(j<0)return;
     if(state.current!==j)info();
     state.current=j;
     const rec=option();
     picked=rec.score.plan.rows.reduce((a,b)=>a.area_m2>b.area_m2?a:b).id;
     q('Cards').querySelectorAll('button').forEach((b,i)=>b.setAttribute('aria-pressed',String(i===j)));
     q('Map').style.setProperty('--plan-colour',['#087d70','#335e87','#d66a2b'][j]);
     detail();locate();update();plot?.update(state.proof,id)
   }
   function detail(){
     const p=state.proof,o=option(),score=o.score,plan=score.plan,b=score.baseline,a=score.design,
          isRG=score.kind==='rg',mixed=score.kind==='mixed',hc=o.hydraulic,host=q('Result');
     const row=(label,v1,v2)=>'<tr><th>'+label+'</th><td>'+v1+'</td><td>'+v2+'</td></tr>';
     const stamp=v=>v?esc(v.slice(5,16).replace('T',' ')):'—';
     const warnings=Array.from(new Set([...p.hydraulic.warnings,...hc.warnings]));
     const remove=plan.rows.reduce((a,r)=>a+r.removed_m2,0);
     const ground=p.ground?.options?.[score.id];
     function siteDetail(r){
       const parts=ground?.[r.id];
       if(!parts?.length)return '';
       const worst=parts.reduce((a,b)=>a.delta>b.delta?a:b);
       const grade=Math.max(...parts.map(v=>v.slope));
       return '<small class="ad-grade">'+t('原位单块最大高差 ','Max. original relief ')+fmt(worst.delta,3)+' m · '+t('最陡 ','Max. grade ')+fmt(grade,1)+'%</small>'
     }
     function siteCheck(){
       if(!ground)return p.ground?.unavailable?'<p class="ad-caution">'+t('地形过于复杂，未能核查单块高差。','Footprint relief unavailable. Check the terrain in 3D.')+'</p>':'';
       const worst=plan.rows.filter(r=>r.method==='rg'||isRG).flatMap(r=>ground[r.id].map(part=>({...part,id:r.id}))).sort((a,b)=>b.delta-a.delta)[0];
       const note=worst&&worst.delta>.150001;
       const view='<button type="button" id="adGroundView">'+icon('map')+' '+t('查看平剖图','View section')+'</button>';
       if(!note)return '<section class="ad-ground ad-relief"><p>'+t('按原位地形测量，未模拟场地整平。','Measured on original terrain. Grading is not simulated.')+'</p>'+view+'</section>';
       const label=worst.id+(state.names?.[worst.id]?' · '+state.names[worst.id]:'');
       return '<section class="ad-ground"><b>'+t('先核查竖向设计','Check grading')+'</b><p>'+esc(label)+t(' 的花园原位高差达 ',' · Original garden footprint relief ')+fmt(worst.delta,3)+' m'+t('。模型假设平底、蓄水深 0.15 m。请核对整平、溢流路径和现状用途。',' versus 0.15 m storage on a level bed. Verify grading, overflow and current use.')+'</p>'+
         view+(state.locked.size+1<rows.length?'<button type="button" id="adProtect" data-key="'+esc(worst.id)+'">'+t('禁改 ','Protect ')+esc(worst.id)+t(' 并调整条件',' and edit limits')+'</button>':'')+'</section>'
     }
     host.innerHTML=`<div class="ad-open"><small>${role(o.role)}　/　0${state.current+1}</small>
        <b>${kind(score.kind)}　${fmt(score.area_m2)} m²</b>
        <span>${plan.rows.length} ${t('个汇水区',plan.rows.length===1?'zone':'zones')}　·　${isRG||mixed?plan.rows.reduce((a,r)=>a+(r.units||0),0)+t(' 个单元',' units'):t('不透水面转透水面','Convert paving to pervious cover')}</span></div>
        ${p.storms?'<button id="adStormData" class="ss-jump" type="button">'+t('以下为工程原雨　·　查看全部场次 →','Project rain below · All storms →')+'</button>':''}
        <div class="ad-config">
        <div class="ad-gains">
         <div><span>${t('径流削峰','Peak reduction')}</span><strong>${fmt(score.peak_reduction_pct)}%</strong><small>${fmt(score.peak_drop)} ${units(a.flow)}</small></div>
         <div><span>${t('径流减量','Volume reduction')}</span><strong>${score.volume_resolved?fmt(score.volume_reduction_pct)+'%':'—'}</strong><small>${score.volume_resolved?fmt(score.volume_drop_m3)+' m³':t('在舍入误差范围内','Within rounding')}</small></div>
        </div>
        <table class="ad-table"><thead><tr><th>${t('全场径流','Site runoff')}</th><td>${t('现状','Reference')}</td><td>${t('方案','Design')}</td></tr></thead><tbody>
         ${row(t('峰值','Peak')+' · '+units(a.flow),fmt(b.peak),fmt(a.peak))}
         ${row(t('峰时','Peak time'),stamp(b.peak_time),stamp(a.peak_time))}
         ${row(t('总量','Total')+' · m³',fmt(b.volume_m3,1),fmt(a.volume_m3,1))}
        </tbody></table>
        ${siteCheck()}
        <div class="ad-breakdown"><b>${t('分区改造清单','Work by catchment')}</b>
         <p class="ad-fine">${t('等效减少不透水面积','Equivalent impervious area removed')}　${fmt(remove)} m²</p>
         ${plan.rows.map(r=>'<button type="button" data-area="'+esc(r.id)+'"><strong>'+esc(r.id)+(mixed?' · '+kind(r.method):'')+(state.names?.[r.id]?' · '+esc(state.names[r.id]):'')+'</strong><span>'+fmt(r.area_m2)+' m²</span><small>'+(isRG||r.method==='rg'?r.units+' × '+fmt(r.unit_area_m2)+' m²'+t('　接入 ','　Inlet ')+fmt(r.from_imperv_pct,1)+'%':t('不透水率 ','Impervious ')+fmt(r.before,2)+'% → '+fmt(r.after,2)+'%')+'</small>'+siteDetail(r)+'</button>').join('')}
        </div>
        <p class="ad-fine">${t('按分区计算。图上位置为概念选址，需现场核实可建范围。','Runoff is modelled per zone. Verify proposed sites in the field.')}</p>
        ${warnings.length?'<p class="ad-caution">SWMM　'+t('警告','Warnings')+'　'+warnings.map(esc).join(', ')+'</p>':''}
        <details><summary>${t('水量核查与计算依据','Checks and assumptions')}</summary>
        <p>${t('模型降雨','Model rainfall')}　${fmt(a.rain_mm,3)} mm<br>${t('报告步长','Report step')}　${a.step_s} s　/　${a.n} ${t('步','reports')}</p>
        <p>${t('峰值来自已保存时刻，可能遗漏短峰。总量取 RPT 全场地表径流，不含另列的设施暗排，分辨率约 ','Peaks use saved times and can miss short spikes. Full-run RPT surface runoff excludes separately reported drains. Resolution is about ')}${fmt(a.volume_quantum_m3,3)} m³。</p>
        <p>${t('径流水量误差','Runoff balance error')}　${fmt(b.continuity_pct,3)}% → ${fmt(a.continuity_pct,3)}%<br>
        ${t('管网水量误差','Routing error')}　${hc.routing_pct==null?'—':fmt(hc.routing_pct,3)+'%'}<br>
        ${t('报告间溢流积分','Flooding over samples')}　${fmt(p.hydraulic.sampled_flood_m3)} → ${fmt(hc.sampled_flood_m3)} m³</p>
        <p>${mixed?t('去硬化区仅调整非设施地表不透水率。花园区按混合地表比例占地，接入比例指区内不透水面导向花园的比例。两类措施共用一个面积上限。','Depaving changes non-LID imperviousness. Gardens replace mixed cover. Inlet is the share of impervious area draining to gardens. Both share one area limit.'):isRG?t('假设设施按原地表比例占地。非设施区不透水率保持不变，接入比例为本区不透水面导向设施的比例。','Assumes mixed cover and unchanged non-LID impervious percentage. Inlet is the share of impervious area connected to gardens.'):t('面积按非设施地表的比例变化折算。只调整不透水率，不改管网。','Area follows the change in non-LID impervious cover. The network remains unchanged.')}</p>
        </details>
        <details><summary>${t('候选筛选记录','Screening log')}</summary>
          <p>${p.generated} ${t('个候选','generated')} · ${p.computed} ${t('个完成模拟','simulated')} · ${p.selection.pareto.length} ${t('个非劣解','non-dominated')}</p>
          <p>${t('先满足设定目标，再比较峰值、总量和占地。只推荐本次试算中有改善且互有差异的组合。未估算造价或工程安全性。','Screen by targets, then compare peak, volume and footprint. Only distinct improvements in this sample are shown. Cost and engineering safety require separate checks.')}</p>
          ${o.role==='balanced'?'<p>'+t('综合平衡须位于两项优先方案之间，且差距可辨。比较两项各自达到本次最好值的比例，优先提高其中较弱的一项。','A balanced trial sits measurably between the two leaders. It keeps the largest lower share of their gains.')+'</p>':''}
          ${exclusions()}
        </details></div>`;
     if(q('GroundView'))q('GroundView').onclick=e=>window.PlacementDetail({
       count:1,t,fmt,action,trigger:e.currentTarget,originalSite:true,
       op:()=>send('groundPage',{ticket:p.ticket,id:score.id,lang})
     });
     if(q('Protect'))q('Protect').onclick=e=>{
       const id=e.currentTarget.dataset.key;
       state.locked.add(id);state.zone=id;state.proof=null;
       picked=null;revised=null;optionsPage();q('Lock').focus()
     };
     if(p.storms)q('StormData').onclick=reviewStorm;
     const alerts=new Map();
     for(const h of [p.hydraulic,hc]){
       for(const w of h.audit?.warnings||[]){
          const msg=w[lang]||w.en;
          if(w.code!=='nonconvergence')alerts.set(w.code,msg);
       }
     }
     const nc=[p.hydraulic,hc].map(h=>h.audit?.not_converging_pct);
     if(nc.some(n=>n>0)){
        alerts.set('wave',t('未收敛步占比（现状 → 方案）','Non-convergent steps (ref → plan)')+'　'+nc.map(n=>n==null?'—':fmt(n)+'%').join(' → ')+t('。请核查汇流步长。','. Check routing step.'));
     }
     const config=host.querySelector('.ad-config');
     if(alerts.size)config.querySelector('.ad-gains').insertAdjacentHTML('afterend','<div class="ad-caution">'+Array.from(alerts.values()).map(esc).join('<br>')+'</div>');
     const last=config.querySelector('details:last-child');
     if(p.storms){
        const s=p.storms;
        last.querySelectorAll('p')[1].textContent=t('只在本批可落位的试算中选择。各场都应满足目标，并核对溢流与积水。以各自最小削峰率、最小减量下限和占地比较，过程线对应工程原雨。','Each storm must pass. Rank by minimum peak reduction, minimum lower volume bound and footprint. The curves use project rainfall.');
        if(o.role==='balanced')last.querySelectorAll('p')[2].textContent=t('综合平衡以跨场最小改善量相对于各项最佳值的较低比例选取。','Balance uses the lower retained share of the two best worst-case reductions.');
     }
     if(p.volume_only){
        config.querySelector('.ad-gains div').remove();config.querySelector('.ad-gains').style.gridTemplateColumns='1fr';
        config.querySelectorAll('tbody tr:not(:last-child)').forEach(row=>row.remove());
        last.querySelectorAll('p')[1].textContent=t('本次只按整场地表径流总量与措施占地筛选。','This search ranks full-run surface runoff and footprint only.');
     }
     host.scrollTop=0;
     host.querySelectorAll('[data-area]').forEach(button=>button.onclick=()=>{picked=button.dataset.area;update();locate()})
   }
   function resultPage(){
     dispose();panel='result';
     const p=state.proof;
     q('Status').textContent=t('02　比选方案','02　Compare')+'　　　 SWMM　'+p.computed+' / '+p.generated;
     body.innerHTML=`<div class="ad-left ad-reviewed">
        <div id="adCards">${p.options.map(({role:k,score:s},j)=>`<button type="button" data-choice="${j}" style="--choice:${['#087d70','#335e87','#bb5323'][j]}">
          <b>0${j+1}　${role(k)}</b><small>${kind(s.kind)}　${fmt(s.area_m2)} m²</small></button>`).join('')}</div>
        <div id="adMap"></div>
        <div class="mv-position"><div id="adLocation"></div>${action('Inflow',t('接水试算','Test inflow'),'','chart-spline')}${action('Move',t('调整位置','Move footprint'),'','map')}</div>
        <div id="adChart"></div>
     </div><aside class="ad-panel" id="adResult"></aside>`;
     q('Footer').innerHTML=action('Edit',t('调整条件','Edit limits'),'','settings-2')+'<div class="ad-space"></div>'+
          (p.volume_only?'':action('Models',t('三维落位','Place in 3D'),'','box'))+
          check('PSD',t('含分层 PSD','Layered PSD'),state.psd)+action('Save',t('导出全套','Export set'),'','download')+
          action('Adopt',t('采用并复算','Use and run'),'ad-primary','play');
     if(p.storms){
        q('Edit').insertAdjacentHTML('afterend',action('ReviewStorm',t('多场结果','Storm checks')));
        q('ReviewStorm').onclick=reviewStorm;
        q('Status').textContent=p.storms.events.length+t(' 场　·　通过 ',' storms · passed ')+p.storms.count+' / '+p.generated
     }
     q('PSD').onchange=e=>state.psd=e.target.checked;
     q('Cards').querySelectorAll('button').forEach(b=>b.onclick=()=>choose(p.options[+b.dataset.choice].score.id));
     q('Edit').onclick=()=>{state.proof=null;optionsPage()};
     const moveNow=(direct)=>window.MoveStudio.open({send,p,option:option(),picked,t,lang,trigger:q(direct?'Inflow':'Move'),onUse:confirmDraft,direct}).catch(no);
     q('Move').onclick=()=>moveNow(false)
     q('Inflow').onclick=()=>moveNow(true)
     q('Save').onclick=saveSet;q('Adopt').onclick=()=>confirmDraft();
     if(q('Models'))q('Models').onclick=()=>SiteChoices({note:q('Note'),send,t,option,proof:p,fmt,action,check,block,info,no,
        preview:(value,first=false)=>{
          const layout=option().layout;
          revised=value?{...layout,rows:layout.rows.map(r=>({...r,parts:value.rows.find(o=>o.id===r.id).parts}))}:null;
          if(first&&revised){
            const different=revised.rows.find((r,i)=>r.parts.some((p,j)=>JSON.stringify(p.xy)!==JSON.stringify(layout.rows[i].parts[j].xy)));
            if(different)picked=different.id
          }
          update();locate();
          if(first)view?.focus(picked)
        }
     });
     mount();
     if(!p.volume_only)plot=ConceptChart(q('Chart'),lang,choose);
     else q('Chart').innerHTML='<div class="ad-volumes"><b>'+t('整场地表径流总量 · m³','Full-run surface runoff · m³')+'</b>'+
       [p.selection.baseline.volume_m3,...p.options.map(o=>o.score.design.volume_m3)].map((v,i)=>'<div><span>'+(i?'0'+i:t('现状','Base'))+'</span><em><i style="width:'+Math.min(100,v*100/Math.max(.0001,p.selection.baseline.volume_m3))+'%;background:'+['#778e9a','#087d70','#335e87','#bb5323'][i]+'"></i></em><b>'+fmt(v,1)+'</b></div>').join('')+'</div>';
     choose(option().score.id)
   }
   async function saveSet(){
     if(hold)return;
     block(true);
     if(state.proof?.storms)info(t('选择保存位置。StormChecks 中包含逐场工程、核查表和矩阵图。','Choose a folder. StormChecks contains paired INPs, results and matrix.'));
     else info(t('请选择新目录的上级位置。将写出原工程、入选 INP、分区表与 A3 比选图。','Choose a destination. This includes the reference and selected INPs, measures and A3 artwork.'));
     try{
        const out=await send('save',{ticket:state.proof.ticket,lang,psd:state.psd});
        if(!out){info();return}
        const terrain=out.terrain?t('　含原位剖面 Terrain/Ground.pdf','  Ground profiles in Terrain/Ground.pdf'):
           out.checked?t('　地形覆盖不足或过密，详见 Ground.json。','  Terrain incomplete or too dense. See Ground.json.'):'';
        const board=out.overview?t('　先看 StormChecks/Overview.pdf','  Start with StormChecks/Overview.pdf'):'';
        info(t('已另存 ','Saved ')+out.count+t(' 个文件　·　',' files　·　')+out.folder+board+terrain);
        q('Note').insertAdjacentHTML('beforeend',action('Reveal',t('打开目录','Open folder'),'','folder-open'));
        q('Reveal').onclick=()=>send('reveal',{ticket:state.proof.ticket}).catch(no)
     }catch(e){no(e)}finally{block(false)}
   }
   function confirmDraft(study=null){
     if(hold)return;
     const p=state.proof,o=option(),id=o.score.id;
     const canPin=Compare.count()<8;
     const candidate={ticket:p.ticket,id,...(study?{token:study.token}:{})};
     const section=study?.section
     const chosen=study?esc(study.zone)+' · '+t('接水试算 ','Inflow study ')+fmt(study.pct,5)+'%'+(section?t('　·　表层 ','　·　Surface ')+section.height_mm+' mm'+t('　土层 ','　Soil ')+section.soil_mm+' mm':''):role(o.role);
     const alerts=[];
     if(study){
       if(study.line?.excluded)alerts.push(t('剖线穿过禁改区','Section crosses an exclusion'));
       if(study.line?.rise>0.001)alerts.push(t('沿线最大回升 ','Largest rise ')+fmt(study.line.rise,3)+' m');
       if(!study.routed)alerts.push(t('未评估管网','No routing'));
       else if(study.worse)alerts.push(t('存在溢流加重风险','Possible increase in flooding'));
       else if(study.flooded)alerts.push(t('溢流节点 ','Flooded nodes ')+study.flooded);
       if(study.unconverged>0)alerts.push(t('未收敛步 ','Unconverged steps ')+fmt(study.unconverged,2)+'%');
       else if(study.warning)alerts.push(t('请查看报告提示','Review report warnings'));
     }
     q('Note').hidden=false;q('Note').classList.toggle('ad-warn',!!alerts.length);
     q('Note').innerHTML='<div class="ad-approve"><b>'+chosen+'　·　'+fmt(o.score.area_m2)+' m²'+(alerts.length?'　/　'+esc(alerts.join('　·　')):'')+'</b><span>'+
       (section?t('采用本区花园接入比例和构造，只复算原降雨。图纸另存，请复核进水和溢流。','Apply this parcel’s routing share and section for the original storm. Save sheets separately. Verify inflow and overflow. '):study?t('采用所选接入比例，仅复算原降雨。剖线和分块轮廓需另存。请另核管网和模型警告。','Uses the selected share and original rain. Save plans separately. Review routing and warnings. '):'')+
       t('在副本中重新计算，替换当前结果。撤销可恢复原输入。跨方案撤销或重做后，保存时需重新选文件。','Rerun in a copy, replacing displayed results. Undo restores the input. Saving after undo or redo across designs asks for a file.')+'</span>'+
       (canPin?check('Pin',t('将现状锁定为对比基准','Pin the reference for comparison'),true):'<small>'+t('方案对比已满，本次不锁定。','Compare is full. No new pin.')+'</small>')+
       '<div>'+action('No',t('取消','Cancel'))+action('Yes',t('创建副本','Create copy'),'ad-primary')+'</div></div>';
     body.inert=true;q('Footer').inert=true;
     q('No').onclick=()=>{body.inert=false;q('Footer').inert=false;info()};
     q('Yes').onclick=async()=>{
       const pin=!!q('Pin')?.checked;
       if(hold||original!==source)return;
       block(true);
       try{
          const draft=await send(study?'recoverIntake':'recover',candidate);
          after=async()=>{
            if(source!==original)return;
            working=true;$('#app').inert=true;
            try{
              if(pin){
                if(!meta?.job||runData?.external)await simulate();
                if(!meta?.job||source!==original)throw Error(t('现状计算未完成。','Reference run incomplete.'));
                await Compare.keepCurrent(meta,runData.report,api,name,t);
              }
              const copy=await send(study?'draftIntake':'draft',candidate);
              if(copy.text!==draft.text||source!==original)throw Error(t('方案已改变，请重试。','Selection changed. Try again.'));
              adoptCopy(copy);cart.reset();navigate('map');
              await simulate();
              if(meta?.job)navigate(pin?'compare':'map')
            }finally{working=false;$('#app').inert=false}
          };
          block(false);$('#ok').click()
       }catch(e){body.inert=false;q('Footer').inert=false;block(false);no(e)}
     };
     q('No').focus()
   }
   try{
     if(state.proof?.options.length)resultPage();else optionsPage();
     if(fresh&&siteSeed.run)await begin();
     await dialog
   }catch(e){if(dlg.open)$('#ok').click();throw e}
   finally{
      clearInterval(timer);dispose();dlg.classList.remove('ad-dialog');dlg.oncancel=null;working=false;
   }
   if(after)await after()
 }
 return {open,busy:()=>working}
})();
