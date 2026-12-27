/* SWMM 5.1 File > Combine. Files stay in the desktop bridge, never in the model. */
(function(){
'use strict';
function open(){
 if(document.querySelector('#combine7'))return false;
 const en=typeof lang!=='undefined'&&lang==='en';
 const t=(zh,eng)=>en?eng:zh;
 const root=document.createElement('dialog');
 root.id='combine7';root.setAttribute('aria-labelledby','c7-title');
 const item=k=>'<section id="c7-'+k+'"><div class="c7-line"><b>'+k+'</b><strong>'+t('上游接口','Upstream file')+'</strong>'+
  '<button type="button" data-pick="'+k+'">'+t('选择文件…','Choose file…')+'</button></div><div class="c7-info"></div></section>';
 root.innerHTML='<header><small>SWMM 5.1 &nbsp; / &nbsp; ROUTING</small><h2 id="c7-title">'+t('合并水力接口文件','Combine routing files')+'</h2>'+
  '<p>'+t('选择两个上游模型用 SAVE OUTFLOWS 保存的接口文本，生成一份新文件供下游模型读取。','Select two upstream SAVE OUTFLOWS text files to create a new inflow file for a downstream model.')+'</p></header>'+
  '<div class="c7-body"><div class="c7-pair">'+item('A')+item('B')+'</div>'+
  '<section class="c7-result"><div class="c7-line"><b>↳</b><strong>'+t('下游输入预览','Downstream input')+'</strong><code>USE INFLOWS</code></div>'+
  '<div class="c7-info"></div><div class="c7-warnings"></div>'+
  '<label class="c7-ack" hidden><input type="checkbox"> <span>'+t('已核对节点和时间，接受上述处理方式','I checked the nodes and times and accept the handling above')+'</span></label></section>'+
  '<label class="c7-title">'+t('文件说明','Description')+'<input autocomplete="off" type="text" maxlength="120"></label>'+
  '<details><summary>'+t('文件格式、混合口径与下游使用方法','Format, mixing method and downstream use')+'</summary>'+
  '<p>'+t('使用 UTF-8 或 ASCII 格式的 SWMM5 水力接口文本。不要选择 INP、二进制结果、降雨、径流或热启动文件。每份最多 64 MiB、250 万个数据值，至少两个完整时刻。','Use SWMM5 routing text in UTF-8 or ASCII. Do not use INP, binary results, rain, runoff or hot starts. Each file requires at least two complete times, up to 64 MiB and 2.5 million values.')+'</p>'+
  '<p>'+t('取两个文件的节点和变量并集。相同编号不区分大小写。单位须相同，步长须为整倍数，起点须对齐较短步长。流量相加，浓度按流量加权，总流量不超过 0.000001 时浓度记零。有反向流时只支持纯流量文件。','Combine all nodes and variables. IDs match without regard to case. Units must agree. Align starts on the finer grid and use an integer step ratio. Add flows and weight concentrations by flow. At combined flow ≤ 0.000001 concentration is zero. Reverse flow requires flow-only files.')+'</p>'+
  '<p>'+t('核对下游模型有对应编号的节点和污染物，模拟时段与报告记录相符。将新文件放到下游工程旁，在 [FILES] 中引用实际文件名，例如','Check the receiving model for matching node and pollutant IDs and dates. Keep the new file beside its project. Use the actual name in [FILES], for example')+' <code>USE INFLOWS "Combined.dat"</code> '+t('。未匹配的入口可能被求解器忽略。',' . The solver can skip unmatched inflows.')+'</p></details></div>'+
  '<footer><div role="status" tabindex="-1"></div><button type="button" data-close>'+t('关闭','Close')+'</button><button type="button" data-save>'+t('另存新文件…','Save new file…')+'</button></footer>';
 document.body.append(root);
 const get=s=>root.querySelector(s);
 const inputs={},confirm=get('.c7-ack input'),save=get('[data-save]'),title=get('.c7-title input'),message=get('[role=status]'),body=get('.c7-body');
 let ticket=null,merged=null,busy=false;
 title.value=t('上游汇入 · 合并水力接口','Combined upstream inflows');
 const warn={
  identical:t('两份文件内容完全相同，合并会让流量翻倍。','The files have identical content. This will double their flows.'),
  common:t('同名节点的流量会相加。请排除重复来水。','Flows at shared nodes will be added. Check for double counting.'),
  missing:t('某一侧没有的污染物按零浓度处理，可能稀释混合结果。','An absent pollutant contributes zero concentration, which can dilute the mixture.'),
  linear:t('在较短步长上分别线性插值流量和浓度，包括记录中跳过的时刻。','Flows and concentrations are interpolated separately on the finer grid, including skipped times.'),
  outside:t('覆盖两份文件的全部时段。超出一侧实际记录的时刻，该侧取零。','Use the full time span. Each side contributes zero outside its recorded range.'),
  signed:t('含反向流量，同名节点按正负号相加。','Includes reverse flow. Signed values will be added at shared nodes.')
 };
 function status(s,error=false){message.textContent=s;message.classList.toggle('c7-error',error)}
 function line(el,s,cls=''){
  const p=document.createElement('div');p.className=cls;p.textContent=s;el.append(p);return p
 }
 const list=(sample,total)=>sample.join(' · ')+(sample.length<total?' …':'');
 function info(el,m,k){
  el.replaceChildren();
  if(!m){
   line(el,k?t('尚未选择 · .dat 或接口文本','No file selected · .dat or routing text'):t('选好两份文件后自动核对单位、节点和时段。','Choose both files to check units, nodes and dates.'),'c7-muted');
   return
  }
  if(k){
   line(el,m.name,'c7-file');
   if(m.title)line(el,m.title,'c7-caption').title=m.title
  }
  line(el,m.nodes+t(' 个节点',' nodes')+'   ·   '+m.periods+t(' 个时刻',' times')+'   ·   '+m.step+' s   ·   '+m.params[0][1],'c7-stats');
  line(el,m.start+' → '+m.end,'c7-dates');
  line(el,list(m.sample,m.nodes));
  if(m.params.length>1)line(el,m.params.slice(1).map(x=>x.join(' ')).join('  ·  '),'c7-qual');
  if(m.common)line(el,t('重合节点','Shared nodes')+' ('+m.common+')  '+list(m.shared,m.common),'c7-overlap')
 }
 function enable(){
  for(const b of root.querySelectorAll('button,input'))b.disabled=busy;
  save.disabled=busy||!merged||!!(merged.warnings.length&&!confirm.checked);
  root.setAttribute('aria-busy',String(busy))
 }
 function draw(){
  for(const k of ['A','B']){
   info(get('#c7-'+k+' .c7-info'),inputs[k],k);
   get('[data-pick='+k+']').textContent=inputs[k]?t('更换…','Change…'):t('选择文件…','Choose file…')
  }
  info(get('.c7-result .c7-info'),merged);
  const w=get('.c7-warnings');w.replaceChildren();
  for(const key of merged?.warnings||[])line(w,warn[key]);
  get('.c7-ack').hidden=!merged?.warnings.length;
  confirm.checked=false;
  enable()
 }
 const call=(op,args={})=>api('combine7',{op,ticket,...args});
 const refs=()=>({A:inputs.A.ref,B:inputs.B.ref});
 async function run(job){
  if(busy)return;
  busy=true;enable();status(t('正在核对…','Checking…'));
  try{const msg=await job();status(msg||'')}
  catch(err){status(err.message||String(err),true)}
  finally{busy=false;enable()}
 }
 function pick(k){
  return run(async()=>{
   let selected;
   try{selected=await call('pick',{slot:k})}
   catch(e){delete inputs[k];merged=null;draw();throw e}
   if(!selected)return;
   inputs[k]=selected;merged=null;
   try{if(inputs.A&&inputs.B)merged=await call('check',refs())}
   finally{draw()}
   if(merged?.warnings.length)body.scrollTop=get('.c7-result').offsetTop-8
  })
 }
 for(const b of root.querySelectorAll('[data-pick]'))b.onclick=()=>pick(b.dataset.pick);
 confirm.onchange=enable;
 save.onclick=()=>run(async()=>{
  const saved=await call('save',{...refs(),title:title.value,confirmed:confirm.checked});
  if(saved)return t('已另存，当前工程未改动','Saved. Current project unchanged')+' · '+saved.path
 });
 root.addEventListener('keydown',e=>e.stopPropagation());
 function release(){
    if(!root.isConnected)return
    root.remove()
    if(ticket)call('close').catch(()=>{})
 }
 function dismiss(){if(busy)return;root.close();release()}
 root.oncancel=e=>{e.preventDefault();dismiss()};
 get('[data-close]').onclick=dismiss;
 root.onclose=release;
 draw();root.showModal();
 run(async()=>{ticket=await call('open')}).then(()=>get('[data-pick=A]')?.focus());
 return true
}
window.Flow7Combine=Object.freeze({open});
})();
