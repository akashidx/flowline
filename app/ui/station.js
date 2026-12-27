/* Node diagnostics. Output is kept separate from the active model and the design shortlist. */
window.Station=(()=>{
 const t=(a,b)=>tr(a,b), v=(x,n=3)=>Number.isFinite(x)?Number(x.toFixed(n)).toLocaleString('en-US',{maximumFractionDigits:n}):'—',
   sign=x=>x>0?'+'+v(x):v(x),cl=x=>x>0?'st-warm':x<0?'st-good':'', many=a=>a?.length?esc(a.join(' · ')):'—',
   fmt=(z,n=3)=>z==null?'—':v(z,n),tag=i=>String.fromCharCode(i+65);
 const msg=e=>{const x=String(e.message||e).split(' / ');return x.length===1?x[0]:x[lang==='zh'?0:1]};
 const clock=(s,i)=>i==null?'—':new Date(Date.parse(s.start+'Z')+i*s.step*1000).toISOString().slice(0,19).replace('T',' ');
 const verdict=x=>({
   flip:t('改变步长后，改善方向反转','The change reverses sign'),
   up:t('各组溢流峰值都升高','Peak flooding rises in all checks'),
   down:t('各组溢流峰值都降低','Peak flooding falls in all checks'),
   tie:t('各组均无可辨别的峰值差','No difference at report precision'),
   mixed:t('部分组别无明显变化','Some trials show no change'),
   uncertain:t('不足以判断改善方向','Inconclusive comparison'),
   single:t('现状复核','Existing model')})[x];
 function notices(q){
    const sides=q.rows.flatMap(r=>q.choice?[r.base,r.design]:[r.base]);
    const issue=sides.some(a=>a.errors.length),nc=Math.max(...sides.map(a=>a.nonconverging)),error=Math.max(...sides.map(a=>Math.abs(a.error)));
    const missed=sides.some(a=>a.missed),up=Array.from(new Set(q.rows.flatMap(r=>r.other_rises?.map(a=>a.id)||[])));
    const flags=[
       q.diagnostic?t('仅诊断，未通过全部筛查','Diagnostic only. Screening failed.'):null,
       issue?t('汇流误差过大','Routing error above limit'):null,
       missed?t('有记录遗漏短峰','Saved output misses flooding'):null,
       nc?t('最高未收敛占比 ','Nonconvergence up to ')+v(nc)+'%':null,
       t('最大汇流误差绝对值 ','Max absolute routing error ')+v(error)+'%',
       up.length?t('其他节点峰值升高 ','Peak increases elsewhere ')+many(up.slice(0,4))+(up.length>4?' …':''):null
    ].filter(Boolean);
    return '<div class="st-flags">'+flags.map(x=>'<span>'+x+'</span>').join('')+'</div>'
 }
 async function open(context,id){
   if(document.getElementById('station60'))return;
   const d=document.createElement('dialog');d.id='station60';document.body.appendChild(d);
   const find=s=>d.querySelector(s),manyItems=s=>d.querySelectorAll(s),listen=(el,fn)=>find('[data-st="'+el+'"]').onclick=fn;
   let meta,key,busy=false,result=null,dead=false,page='peak',file='',choice=id,activeLink=0,side='base';
   const call=(op,extra={})=>api('station',{op,key,...extra});
   const button=(key,text,cls='')=>'<button type="button" data-st="'+key+'" class="'+cls+'">'+text+'</button>';
   const close=()=>{if(!busy){dead=true;d.close();d.remove()}};
   d.oncancel=e=>{e.preventDefault();close()};
   d.onkeydown=e=>e.stopPropagation();
   const foot=html=>'<footer><span class="st-message" aria-live="polite"></span>'+html+'</footer>';
   const main=()=>find('.st-main'),say=s=>{if(!dead&&find('.st-message'))find('.st-message').textContent=s};
   const head=(title,sub)=>'<header><div><small>'+t('节点复核','NODE CHECK')+'　/　'+esc(sub)+'</small><h2>'+title+'</h2></div>'+button('close','×','st-close')+'</header>';
   function error(e){
      busy=false;
      d.innerHTML=head(t('暂时无法复核','Cannot start the check'),'SWMM 5.1')+'<section class="st-main"><p class="st-alert">'+esc(msg(e))+'</p></section>'+foot(button('back',t('返回','Back')));
      listen('back',close);listen('close',close)
   }
   const stormLabel=s=>({
      record:t('工程原雨','Original'),reverse:t('时序逆转','Reverse'),front:t('前峰递减','Early peak'),back:t('后峰递增','Late peak'),
      high:t('雨强 +25%','Rain +25%'),low:t('雨强 −25%','Rain −25%'),flat:t('均匀分配','Uniform'),custom:t('另载雨量','Imported')
   })[s.event.slice(3)]||s.label?.slice(5,16).replace('T',' ')||s.event;
   async function events(){
      if(!meta.choice)return;
      const k=key,chosen=choice;
      const set=await call('events',{node:chosen,ticket:context.ticket,choice:meta.choice});
      if(k!==key||dead||busy||choice!==chosen||!find('#stEvents'))return;
      const top=Math.max(0,...set.map(x=>x.design?.peak||0));
      const scale=Math.max(top,...set.map(x=>x.base?.peak||0))||1;
         const elapsed=s=>s?s.replace(' ',t(' 天 ',' d ')):'—';
       const items=set.map((e,i)=>{
         const peak=e.design?.peak,current=i===context.index;
         return '<button type="button" data-storm="'+i+'" aria-pressed="'+current+'" '+(!e.base||!e.design?'disabled':'')+'>'+
          '<strong>'+(i+1)+' '+esc(stormLabel(e))+'</strong>'+
          '<div class="st-pairline"><i style="width:'+100*(e.base?.peak||0)/scale+'%"></i><i style="width:'+100*(peak||0)/scale+'%"></i></div>'+
          '<span>'+v(e.base?.peak)+' → '+v(peak)+'</span><small>'+(e.design==null?t('无记录','No record'):peak===top&&peak>0?t('最高 ','Highest ')+elapsed(e.design.time):elapsed(e.design.time))+'</small></button>'
      });
      find('#stEvents').innerHTML='<h3>'+t('逐场溢流峰值　现状 → 方案','Flood peaks　Base → design')+' · '+meta.flow+'</h3>'+
        '<div class="st-mini">'+items.join('')+'</div>'+
        '<p class="st-small">'+t('同一方案在原设置下逐场对照。选一场复算。峰时为模拟开始后第几天、时分。','Original settings for this layout. Select a storm. Times are elapsed days and hh:mm.')+'</p>';
      manyItems('[data-storm]').forEach(b=>b.onclick=()=>{
         const i=+b.dataset.storm;
         if(i!==context.index){context={...context,index:i};prepare()}
      })
   }
   async function prepare(){
      d.className='st-setup';d.innerHTML='<section class="st-main">'+t('核对输入和报告范围…','Checking source and report coverage…')+'</section>';
      try{
       meta=await call('prepare',context);
       if(dead)return;
       key=meta.key;
       if(!meta.nodes.includes(choice))choice=meta.nodes[0];
       const label=meta.choice?meta.event+' · '+meta.choice.slice(0,8):t('当前模拟','Current run');
       d.innerHTML=head(t('选择关注节点','Choose a node'),label)+'<section class="st-main">'+
          '<div class="st-pick"><label>'+t('检查井或其他节点','Node ID')+'<select id="stNode">'+meta.nodes.map(n=>'<option'+(choice===n?' selected':'')+'>'+esc(n)+'</option>').join('')+'</select></label>'+
          '<div><small>'+esc(meta.start.replace('T',' '))+'</small><strong>'+t('原始时段 ','Full period ')+v(meta.seconds/3600,2)+' h　·　'+meta.flow+'</strong></div></div>'+
          (meta.choice?'<div id="stEvents"></div>':'')+'<h3>'+t('同一场雨，分开核对两种间隔','Same storm, two separate intervals')+'</h3>'+
          '<div class="st-plan">'+meta.steps.map(([r,s],i)=>'<div><b>'+tag(i)+' '+(i===0?t('原设置','Original'):r===meta.steps[0][0]?t('加密记录','Resample'):t('缩短步长','Refine'))+'</b><span>'+t('水力上限 ','Routing ≤ ')+r+' s</span><span>'+t('保存间隔 ','Save every ')+s+' s</span></div>').join('')+'</div>'+
          '<p>'+t('水力上限决定求解器每一步最多前进多久。保存间隔决定记录有多密。两次记录之间仍可能出现短时溢流。','The routing limit caps each solver step. The reporting interval controls saved samples. Short events may fall between them.')+'</p>'+
          (meta.diagnostic?'<p class="st-alert">'+t('此案未通过全部筛查。复算只用于定位疑点，不能把它改成入选方案。','This layout did not pass every screen. Checking it cannot promote it to the shortlist.')+'</p>':'')+
          '<p>'+t('仅运行独立副本，当前工程及结果保持不变。预计二进制结果约 ','Separate copies only. Your model and results are unchanged. Estimated binary output ')+v(meta.size/1048576,1)+' MB</p></section>'+
          foot(button('back',t('取消','Cancel'))+button('run',t('开始复核','Run checks')+' · '+meta.runs+t(' 次',' runs'),'st-primary'));
       find('#stNode').onchange=e=>{choice=e.target.value;events().catch(error)};
       listen('close',close);listen('back',close);listen('run',run);
       await events();
      }catch(e){if(!dead)error(e)}
   }
   async function run(){
      busy=true;
      d.innerHTML=head(t('正在复核 ','Checking ')+esc(choice),meta.event)+'<section class="st-main"><progress max="'+meta.runs+'" value="0"></progress><p id="stStep">'+t('准备独立副本…','Preparing separate copies…')+'</p></section>'+foot(button('cancel',t('停止复算','Stop')));
      find('[data-st=close]').disabled=true;
      let waiting=false;
      const stop=async()=>{find('[data-st=cancel]').disabled=true;say(t('正在停止…','Stopping…'));await call('cancel')};
      listen('cancel',stop);
      const timer=setInterval(async()=>{
         if(waiting)return;waiting=true;
         try{const x=await call('progress');if(find('progress')&&x?.stage==='running'){
            find('progress').value=x.done;
            find('#stStep').textContent=(x.done+1)+' / '+x.total+'　'+(x.side==='base'?t('现状','Reference'):t('方案','Design'))+'　'+x.routing+' s / '+x.report+' s'
         }}catch{}finally{waiting=false}
      },220);
      try{
        const q=await call('run',{...context,node:choice});
        busy=false;
        if(q.cancelled){close();return}
        result=q;page='peak';file='';activeLink=0;side='base';display()
      }catch(e){error(e)}finally{clearInterval(timer)}
   }
   function display(){
     const q=result;d.className='st-view';
     const title=esc(q.node)+'　'+(q.choice?verdict(q.status):q.rows.some(a=>a.base.missed)?t('有溢流未被记录','Flooding missed by saved values'):verdict(q.status));
     d.innerHTML=head(title,(q.choice?q.event+' · '+q.choice.slice(0,8):t('当前工程','Current project'))+'　/　'+q.unit)+
        '<div class="st-strip">'+button('peak',t('溢流与步长','Flooding & steps'))+button('pipe',t('来水与管道','Network & flow'))+
        '<span>'+esc(q.start.replace('T',' '))+'　·　'+v(q.seconds/3600,2)+' h</span></div>'+
        '<section class="st-main"></section>'+foot(button('other',t('换一个节点','Change node'))+button('save',t('保存诊断图与证据','Export plate & records'),'st-primary'));
     listen('close',close);listen('other',prepare);listen('save',save);
     function switchTab(x){
       page=x;
       for(const z of ['peak','pipe'])find('[data-st='+z+']').setAttribute('aria-pressed',x===z);
       if(page==='peak')peaks(q);else network(q);
       main().scrollTop=0
     }
     listen('peak',()=>switchTab('peak'));listen('pipe',()=>switchTab('pipe'));switchTab(page)
   }
   async function save(){
     if(busy)return;
     if(file){try{await call('reveal')}catch(e){say(msg(e))}return}
     busy=true;const b=find('[data-st=save]');
     for(const z of ['save','other','close'])find('[data-st='+z+']').disabled=true;
     say(t('选择文件夹后生成分层 PSD、PDF、SVG、PNG 与复算文件…','Choose a folder for layered PSD, PDF, SVG, PNG and solver files…'));
     try{
        const r=await call('export',{lang});
        file=r?.folder||'';say(file?t('已核验 ','Verified ')+file+(r.context?'':t('　缺少平面范围，已省略位置图',' · Map omitted. Missing coordinates or extent.')):'');
        if(file)b.textContent=t('打开文件夹','Open folder')
     }catch(e){say(msg(e))}finally{busy=false;for(const z of ['save','other','close'])find('[data-st='+z+']').disabled=false}
   }
   function peaks(q){
      const pair=!!q.choice,rows=q.rows,base=t('现状','Base'),plan=t('方案','Design');
      const names=pair?base+' / '+plan:base;
      const f=(r,k,n=3)=>v(r.base[k],n)+(pair?' / '+v(r.design[k],n):'');
      const peakDiff=pair?t('方案 − 现状','Design − base'):t('记录峰值','Saved peak');
      const wholeNote=t('全程缩略图按时段保留极值，选点读取原记录。','The overview preserves binned extremes. Select a time to read the stored sample.');
      const summary=q.status==='flip'?t('差值变号，不能据此判断方案优劣。先核查逆坡、反向流记录和收敛情况。','A sign change prevents ranking. Review elevations, flow reversal and convergence.'):
         pair?t('比较两案各自的溢流峰值。差为正表示方案峰值较高。不能用该节点单独判定方案安全。','Positive means a higher design peak. One node cannot establish safety.'):
         t('峰值取自水力计算步。OUT 是保存时刻的值，两者可能不同。井内水深不能代表路面积水深度。','Solver peaks can differ from OUT samples. Node depth is not street flooding.');
      main().innerHTML=notices(q)+'<div class="st-title"><b>'+t('各组溢流峰值','Flood peaks')+' · '+q.unit+'</b><span>'+t('计算取 RPT，记录取 OUT','Solver peaks from RPT, saved peaks from OUT')+'</span></div>'+
       '<div class="st-scroll"><table><thead><tr><th>'+t('组别','Run')+'</th><th>'+t('水力上限','Routing limit')+'</th><th>'+t('保存间隔','Save every')+'</th><th>'+t('计算峰值','Solver peak')+'<small>'+names+'</small></th>'+
       (pair?'<th>'+peakDiff+'<small>'+t('各自峰值差','Peak difference')+'</small></th>':'')+
       '<th>'+t('记录峰值','Saved peak')+'<small>'+names+'</small></th><th>'+t('最大井内水深','Max node depth')+'<small>'+names+' · '+q.length+'</small></th><th>'+t('未收敛','Unconverged')+'<small>'+names+' · %</small></th></tr></thead><tbody>'+
       rows.map((r,i)=>'<tr><td><b>'+tag(i)+'</b> '+(!i?t('原设置','Original'):r.routing===rows[0].routing?t('加密记录','Resample'):t('缩短步长','Refine'))+'</td><td>'+r.routing+' s</td><td>'+r.report+' s</td><td>'+f(r,'peak')+'</td>'+
       (pair?'<td class="'+cl(r.delta)+'"><strong>'+sign(r.delta)+'</strong></td>':'')+
       '<td class="'+(r.base.missed||r.design?.missed?'st-warm':'')+'">'+f(r,'saved')+'</td><td>'+f(r,'depth')+'</td><td>'+f(r,'nonconverging')+'</td></tr>').join('')+
       '</tbody></table></div><p class="st-info">'+summary+'</p>'+
       '<div class="st-title"><b>'+t('最细一组的记录','Finest saved series')+' · '+tag(rows.length-1)+' / '+q.traces.step+' s</b>'+
       '<div>'+button('whole',t('全程','Full'))+button('here',t('现状峰附近','Base peak'))+(pair?button('there',t('方案峰附近','Design peak')):'')+'</div></div>'+
       '<div id="stGraph"></div><div class="st-live"></div>'+
       '<p class="st-small">'+t('点为保存时刻。可点选图线或用左右方向键查看同步流量。保存时刻没有溢流，不代表全过程无溢流。','Each point is a saved value. Click or use arrow keys to compare the same instant. Zero samples cannot rule out shorter events.')+'</p>';
      const tx=q.traces,ref=rows.at(-1);
      const draw=mode=>{
        const peak=mode==='there'?ref.design?.saved_i:ref.base.saved_i;
        if(peak==null)mode='whole';
        const N=tx.base.length,lo=mode==='whole'?0:Math.max(0,Math.min(peak-10,N-21)),hi=mode==='whole'?N-1:Math.min(N-1,lo+20);
        for(const a of ['here','whole','there']){
          const el=find('[data-st='+a+']');
          if(el){el.setAttribute('aria-pressed',a===mode);el.disabled=(a==='there'&&ref.design?.saved_i==null)||(a==='here'&&ref.base.saved_i==null)}
        }
        const W=940,H=165,left=65,right=922,span=right-left;
        const values=pair?[tx.base,tx.design]:[tx.base];
        let top=0;
        for(const a of values)for(let i=lo;i<=hi;i++)top=Math.max(top,a[i]);
        const x=i=>left+span*(i-lo)/Math.max(hi-lo,1),y=f=>132-114*f/(top||1);
        const fixed=n=>n.toFixed(2);
        let svg='<svg viewBox="0 0 '+W+' '+H+'" tabindex="0" role="slider" aria-label="'+t('同步溢流记录','Simultaneous samples')+'" aria-valuemin="'+lo+'" aria-valuemax="'+hi+'">';
        for(const a of top?[0,.5,1]:[0]){
           const yy=y(a*top);
           svg+='<path d="M65 '+yy+'H922" stroke="#d1e2e0"/><text x="56" text-anchor="end" y="'+(yy+4)+'">'+v(a*top)+'</text>'
        }
        for(let j=0;j<=4;j++){
           const i=Math.round(lo+(hi-lo)*j/4),stamp=clock(tx,i);
           svg+='<text x="'+x(i)+'" text-anchor="'+(!j?'start':j===4?'end':'middle')+'" y="154">'+stamp.slice((hi-lo)*tx.step>86399?5:11)+'</text>'
        }
        for(const [idx,a] of values.entries()){
           const hue=idx?'#00826f':'#2769ad',keep=[],chunk=Math.max(1,Math.ceil((hi-lo+1)/470));
           for(let b=lo;b<=hi;b+=chunk){
              let u=b,l=b;
              for(let i=b;i<Math.min(b+chunk,hi+1);i++){if(a[i]>a[u])u=i;if(a[i]<a[l])l=i}
              keep.push(Math.min(l,u));if(l!==u)keep.push(Math.max(l,u))
           }
           if(keep.at(-1)!==hi)keep.push(hi);
           svg+='<polyline stroke="'+hue+'" stroke-width="2.3" fill="none" points="'+keep.map(i=>fixed(x(i))+','+fixed(y(a[i]))).join(' ')+'"/>';
           if(keep.length<60)for(const i of keep)svg+='<circle fill="'+hue+'" cx="'+x(i)+'" cy="'+y(a[i])+'" r="3.2"/>'
        }
        find('#stGraph').title=mode==='whole'?wholeNote:'';
        find('#stGraph').innerHTML=svg+'<path class="st-hair" stroke="#9c4b21" stroke-dasharray="4 3"/></svg>';
        const chart=find('#stGraph svg');let cursor;
        function point(i){
          cursor=Math.max(lo,Math.min(hi,i));const a=tx.base[cursor],b=tx.design?.[cursor];
          chart.setAttribute('aria-valuenow',cursor);
          chart.setAttribute('aria-valuetext',clock(tx,cursor));
          find('.st-hair').setAttribute('d','M'+x(cursor)+' 9V135');
          find('.st-live').innerHTML='<strong>'+clock(tx,cursor)+'</strong><b style="color:#2769ad">'+base+' '+v(a)+'</b>'+
           (pair?'<b style="color:#00826f">'+plan+' '+v(b)+'</b><b class="'+cl(b-a)+'">'+t('同一时刻差值 ','Same-time difference ')+sign(b-a)+'</b>':'')+'<span>'+q.unit+'</span>'
        }
        chart.onpointerdown=e=>{const pc=chart.createSVGPoint();pc.x=e.clientX;pc.y=e.clientY;point(Math.round(lo+(hi-lo)*(pc.matrixTransform(chart.getScreenCTM().inverse()).x-left)/span));chart.focus({preventScroll:true})};
        chart.onkeydown=e=>{if(['ArrowRight','ArrowLeft'].includes(e.key)){e.preventDefault();point(cursor+(e.key==='ArrowRight'?1:-1))}};
        point(peak??lo)
      };
      for(const a of ['here','whole','there'])if(find('[data-st='+a+']'))listen(a,()=>draw(a));
      draw(ref.base.saved_i!=null?'here':ref.design?.saved_i!=null?'there':'whole')
   }
   function network(q){
     const a=q.network[side],links=a.links,latest=q.rows.at(-1)[side];
     const spec=(title,data)=>'<div><small>'+title+'</small><strong>'+data+'</strong></div>';
     const direct=t('直接汇入的子区','Direct catchments');
     const pairs=(z)=>esc(z.from)+' → '+esc(z.to);
     const rises=new Map();
     for(const [i,row] of q.rows.entries())for(const r of row.other_rises||[]){
        if(!rises.has(r.id))rises.set(r.id,[]);
        rises.get(r.id).push(tag(i)+' '+sign(r.design-r.base)+(r.downstream?' ↓':''))
     }
     main().innerHTML='<div class="st-title"><b>'+t('沿模型连接查找来水','Trace the model connections')+'</b><div>'+
       (q.choice?button('base',t('现状','Base'))+button('design',t('方案','Design')):'')+'</div></div>'+
       '<div class="st-tiles">'+spec(direct,many(a.direct))+spec(t('直接上游节点','Upstream neighbours'),many(a.adjacent_in))+
       spec(t('节点底高程','Node invert'),fmt(a.invert)+' '+q.length)+spec(t('直接下游节点','Downstream neighbours'),many(a.adjacent_out))+'</div>'+
       '<p class="st-chain">'+t('间接可达子区　','Other connected catchments　')+many(a.indirect)+'</p>'+
       '<div class="st-title"><b>'+t('相邻管段','Local links')+'</b><span>'+tag(q.rows.length-1)+t(' 组　每 ',' · Every ')+q.traces.step+' s · '+q.unit+'</span></div>'+
       (links.length?'<div class="st-net"><div class="st-links">'+links.map((z,i)=>'<button type="button" data-link="'+i+'"><b>'+esc(z.id)+'</b> '+pairs(z)+
         (z.negative!=null?' <em>'+t('有反向','Reverse')+'</em>':'')+'</button>').join('')+'</div><div id="stPipe"></div></div>':'<p>'+t('该节点没有相邻管段。','No adjacent links.')+'</p>')+
       '<p class="st-info">'+t('箭头按输入方向。逆坡或反向流动只提示核查管底高程与水位，不能单独确定致涝原因。','Arrows follow the input orientation. Check levels and elevations. Adverse grade or reversal alone cannot establish the cause.')+'</p>'+
       '<div class="st-tiles">'+spec(t('最大井内水深','Max node depth'),v(latest.depth)+' '+q.length)+spec(t('记录最大水深','Saved max depth'),v(latest.saved_depth)+' '+q.length)+
       spec(t('报告溢流峰时 · 日 时分','Flood peak · d hh:mm'),latest.time?.replace(' ',t(' 天 ',' d '))||'—')+spec(t('局部误差榜记录','Top local errors'),latest.local_error==null?'—':v(latest.local_error)+'%')+'</div>'+
       '<p class="st-small">'+t('局部误差仅在原始报告的最高误差名单中查找，空白不等于零。以上是井内记录，不能据此画道路积水深度。','Local errors are only available for nodes listed in Highest Continuity Errors. Blank is not zero. Node depths cannot map street floods.')+'</p>'+
       (rises.size?'<p class="st-alert">'+t('其他节点的峰值上升　↓ 表示按输入方向在下游　','Other increases　↓ downstream in model orientation　')+q.unit+'<br>'+Array.from(rises,([k,z])=>esc(k)+'　'+z.join(' · ')).join('<br>')+'</p>':'')+
       a.warnings.map(z=>'<p class="st-alert">'+esc(z[lang])+'</p>').join('');
     if(q.choice)for(const k of ['base','design']){
       find('[data-st='+k+']').setAttribute('aria-pressed',side===k);
       listen(k,()=>{side=k;network(q)})
     }
     function link(i){
       const l=links[i];activeLink=i;
       manyItems('[data-link]').forEach(b=>b.setAttribute('aria-pressed',Number(b.dataset.link)===i));
       const flow=(title,k)=>{
          const n=l[k+'_i'],reverse=k==='negative';
          const caption=reverse?esc(l.to)+' → '+esc(l.from):pairs(l);
          const value=n==null?(l.status==='ok'?t('未记录','Not observed'):t('记录不全','Incomplete')):sign(l[k])+' '+q.unit;
          return '<div><small>'+title+'　'+caption+'</small><strong class="'+(reverse&&n!=null?'st-warm':'')+'">'+value+'</strong><small>'+clock(q.traces,n)+'</small></div>'
       };
       const geom=l.from_z!=null&&l.to_z!=null&&l.slope_pct!=null;
       const high=geom&&l.from_z>l.to_z?48:geom&&l.from_z<l.to_z?78:62,low=126-high;
       const profile=geom?'<svg viewBox="0 0 350 127" aria-label="'+t('管底高程示意','Invert diagram')+'">'+
         '<path d="M47 26V94M303 26V94" stroke="#a3babc" stroke-width="15"/><path d="M47 '+high+' L303 '+low+'" stroke="#355c67" stroke-width="11"/>'+
         '<path d="M47 '+high+' L303 '+low+'" stroke="#e2f3ee" stroke-width="5"/><g fill="#274b50" text-anchor="middle">'+
         '<text x="47" y="16">'+esc(l.from)+'</text><text x="303" y="16">'+esc(l.to)+'</text>'+
         '<text x="47" y="113">'+v(l.from_z)+' '+q.length+'</text><text x="303" y="113">'+v(l.to_z)+' '+q.length+'</text>'+
         '<text x="175" y="27" font-weight="bold" fill="'+(l.adverse?'#a44420':'#03685e')+'">'+(l.adverse?t('逆坡 ','Adverse '):t('坡降 ','Grade '))+v(l.slope_pct)+'%</text>'+
         '<text x="175" y="97">'+v(l.length)+' '+q.length+'</text></g></svg>':'<div>'+esc(l.kind)+'　'+pairs(l)+'<br>'+t('无可核实的管底坡降','No verifiable conduit grade')+'</div>';
       find('#stPipe').innerHTML='<div>'+profile+'<small>'+esc(l.id)+' · '+t('管底示意，未按比例','Inverts, not to scale')+'</small></div><div class="st-flows">'+flow(t('正向极值','Positive max'),'positive')+flow(t('反向极值','Negative min'),'negative')+'</div>'
     }
     if(links.length){
        manyItems('[data-link]').forEach(b=>b.onclick=()=>link(Number(b.dataset.link)));
        link(Math.min(activeLink,links.length-1))
     }
   }
   d.showModal();await prepare()
 }
 return {open}
})();
