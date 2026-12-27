/* Recheck a multi-storm search without altering the original map or shortlist. */
window.NodeDesign=(()=>{
 const t=(a,b)=>tr(a,b), f=(v,n=2)=>Number.isFinite(v)?v.toLocaleString('en-US',{minimumFractionDigits:n,maximumFractionDigits:n}):'—';
 const tag=i=>String(i+1).padStart(2,'0'), signed=(v,n=2)=>v==null?'—':(Math.abs(v)<.5*10**(-n)?'':v>0?'+':'−')+f(Math.abs(v),n);
 const note=e=>{let s=String(e?.message||e);return s.includes(' / ')?s.split(' / ')[lang==='en'?1:0]:s};
 const label=k=>({mixed:t('组合','Mixed'),rg:t('雨水花园','Garden'),deseal:t('去硬化','Depave')})[k]||k;
 const measure=z=>esc(z.id)+' '+label(z.kind||z.method)+' '+f(z.area_m2??z.area)+' m²';
 const title=e=>e.grid?e.grid.label.slice(5,13).replace('T',' ')+':00':({
    record:t('工程原雨','Original'),front:t('前峰','Early peak'),back:t('后峰','Late peak'),flat:t('均匀','Uniform'),
    reverse:t('逆序','Reverse'),high:t('雨强 +25%','Rain +25%'),low:t('雨强 −25%','Rain −25%')
 })[e.code]||e.name||e.code;
 const button=(key,text,primary=false)=>'<button type="button" data-fn="'+key+'" class="'+(primary?'fn-primary':'')+'">'+text+'</button>';
 const states=k=>({stopped:t('提前停止','Stopped early'),failed:t('未通过','Failed'),incomplete:t('未查全','Incomplete'),
     unresolved:t('无明显降幅','No clear drop'),unstable:t('差异不稳','Unstable'),insufficient:t('步长单一','One setting'),
     review:t('需查收敛','Check solver'),consistent:t('本组一致','Consistent here')})[k];
 const data=(action,values)=>api('focus',{op:action,...values});
 async function open(proof,id){
   if(document.getElementById('focus61'))return;
   const lesson=proof.lesson||null, pins=lesson?Inp.parse(proof.text):model;
   const d=document.createElement('dialog');d.id='focus61';document.body.appendChild(d);
   let ctx,node,ceiling=null,rows=[],selected=[],extra=true,last,prepared,report,view=0,step=0,cell=0,seq=0,busy=false,dead=false;
   const one=q=>d.querySelector(q),all=q=>Array.from(d.querySelectorAll(q)),find=k=>one('[data-fn="'+k+'"]');
   const digits=()=>ctx?.rate_digits??(['CMS','MGD'].includes(report?.flow)?3:2);
   const rate=x=>f(x,digits()),delta=x=>signed(x,digits()),quantum=()=>10**-digits();
   const read=(op,x={})=>data(op,{text:source,ticket:proof.ticket,...x});
   const bind=(name,fn)=>{if(find(name))find(name).onclick=fn};
   const shut=()=>{if(busy)return;dead=true;seq++;d.close();d.remove()};
   d.oncancel=e=>{e.preventDefault();shut()};d.onkeydown=e=>e.stopPropagation();
   const message=s=>{const m=one('.fn-message');if(m)m.textContent=s};
   const screen=(mode,heading,sub,html,foot)=>{
      if(dead)return;
      d.className='fn-'+mode;
      d.innerHTML='<header><div><small>'+t('节点优化','NODE DESIGN')+'　 /　'+esc(sub)+'</small><h2>'+heading+'</h2></div>'+button('close','×')+'</header><section>'+html+'</section><footer><span class="fn-message" role="status"></span>'+foot+'</footer>';
      find('close').setAttribute('aria-label',t('关闭','Close'));find('close').disabled=busy;bind('close',shut)
   };
   const error=e=>{busy=false;screen('begin',t('本轮无法完成','Cannot complete this check'),'SWMM 5.1','<p class="fn-warn">'+esc(note(e))+'</p>',button('dismiss',t('返回','Back')));bind('dismiss',shut)};
   const pick=()=>{
      busy=false;const ids=selected.slice();
      screen('pick',t('哪口井需要重点保护？','Which node needs attention?'),
        ctx.events+t(' 场雨 · 初选 ',' storms · screened ')+ctx.trials+t(' 案',' layouts'),
        '<div class="fn-inputs"><label>'+t('关注节点','Node')+'<select id="fnNode">'+ctx.nodes.map(k=>'<option value="'+esc(k)+'" '+(node===k?'selected':'')+'>'+esc(k)+(Object.hasOwn(ctx.peaks,k)?'  · '+rate(ctx.peaks[k])+' '+ctx.unit:'')+'</option>').join('')+'</select></label>'+
        '<label>'+t('各场峰值上限','Flood ceiling')+' · '+ctx.unit+'<input id="fnLimit" type="number" step="any" min="0" value="'+(ceiling??'')+'" placeholder="'+t('可留空','Optional')+'"></label><div id="fnBase"></div></div>'+
        '<div id="fnMessage"></div><div id="fnOptions"></div>'+
        '<label class="fn-extra"><input id="fnExtra" type="checkbox" '+(extra?'checked':'')+'><span><b>'+t('再试最多 4 种面积分配','Try up to 4 new area splits')+'</b> '+
        t('仅对组合方案，调整直接汇入该节点的分区。沿用总面积上限、禁改区和退界。','Mixed layouts only. Change a directly connected catchment within the original area, setback and exclusions.')+'</span></label>',
        (last?button('last',t('上次结果','Last check')):'')+button('back',t('返回','Back'))+button('plan',t('核对计算量','Review workload'),true));
      bind('back',shut);find('plan').disabled=true;
      if(last)bind('last',async()=>{try{await loadLast()}catch(e){error(e)}});
      const adjust=()=>{
         const mix=rows.some(r=>selected.includes(r.id)&&r.kind==='mixed');
         one('#fnExtra').disabled=!mix;one('#fnExtra').checked=extra&&mix;
         find('plan').disabled=!selected.length||selected.length>3;
         message(t('已选 ','Selected ')+selected.length+' / 3'+t('　按勾选顺序尝试调整。','  First selection tried first.'));
         all('[data-pick]').forEach(box=>{
            box.disabled=!box.checked&&selected.length>=3;
            box.closest('label').classList.toggle('fn-active',box.checked)
         })
      };
      one('#fnExtra').onchange=e=>{extra=e.target.checked};
      const refresh=async(keep=false)=>{
         let q=++seq;const input=one('#fnLimit');
         node=one('#fnNode').value;
         ceiling=input.value===''?null:input.valueAsNumber;
         find('plan').disabled=true;one('#fnOptions').replaceChildren();one('#fnMessage').replaceChildren();
         one('#fnBase').replaceChildren();one('#fnExtra').disabled=true;
         if(input.validity.badInput||ceiling!==null&&(!Number.isFinite(ceiling)||ceiling<0)){
           message(t('请填非负峰值或留空。','Use a nonnegative value or leave blank.'));return
         }
         message(t('正在读取原报告…','Reading solver reports…'));
         try{
            const d=await read('choices',{node,ceiling});
            if(q!==seq||dead||!one('#fnOptions'))return;
            rows=d.items;
            selected=(keep?ids:[]).filter(k=>rows.some(r=>r.id===k));
            if(!selected.length)selected=rows.slice(0,3).map(r=>r.id);
            one('#fnBase').innerHTML='<small>'+t('现状最大溢流峰值','Highest base flood peak')+'</small><strong>'+rate(d.original)+' '+ctx.unit+'</strong>';
            const info=(!ctx.passes?t('无方案在原设置下全部通过。仅列出诊断方案。','No option passed the original screen. Diagnostic layouts only.'):
                d.reason==='no_flood'?t('原设置下该节点没有正峰值，暂不能按此区分方案。','No positive node peak at original settings. No basis to rank by this node.'):
                d.reason==='no_match'?t('没有初选案满足节点限制。可继续诊断并尝试重新分配。','No match for the ceiling. You can still test changes.'):
                d.reason==='incomplete'?t('有节点报告缺失，需先复算。','Some reports are missing. Recheck first.'):
                t('每案取各场最大溢流峰值。原设置只用于初筛，选择 1–3 案复查。','Largest flood peak across storms at original settings. Select 1–3 for review.'));
            one('#fnMessage').textContent=info;
            one('#fnOptions').innerHTML=rows.map((r,i)=>{
               let tag=r.issue==='missing'?t('缺报告','Missing'):r.issue==='ceiling'?t('超过上限','Above limit'):
                   !r.eligible?t('仅诊断','Diagnostic'):r.leader?t('节点峰值较低','Low node peak'):r.site?t('全场入围','Site shortlist'):t('原设置达标','Screened');
               return '<label class="fn-choice"><input type="checkbox" data-pick="'+i+'" '+(selected.includes(r.id)?'checked':'')+'><span><b>'+esc(r.zones.slice(0,3).map(z=>z.id).join(' + '))+(r.zones.length>3?' …':'')+'</b><small>'+r.id.slice(0,8)+' · '+f(r.area)+' m²</small></span><span><b>'+rate(r.peak)+' '+ctx.unit+'</b><small>'+t('节点最大峰值','Max node peak')+'</small></span><span><b>'+f(r.site_peak,4)+'%</b><small>'+t('最低削峰率','Min peak drop')+'</small></span><span class="'+(!r.eligible||r.issue?'fn-bad':'')+'">'+tag+'</span></label>'
            }).join('');
            all('[data-pick]').forEach(el=>el.onchange=()=>{const k=rows[+el.dataset.pick].id;selected=el.checked?[...selected,k]:selected.filter(id=>id!==k);adjust()});
            adjust()
         }catch(e){if(q===seq)message(note(e))}
      };
      one('#fnNode').onchange=()=>refresh();one('#fnLimit').oninput=()=>refresh();
      bind('plan',async()=>{
          busy=true;find('plan').disabled=true;find('close').disabled=true;
          const refine=one('#fnExtra').checked;
          all('input,select,button').forEach(x=>x.disabled=true);
          message(t('按原限制核对落位…','Checking footprints…'));
          try{
            prepared=await read('prepare',{node,ceiling,ids:selected,refine});
            busy=false;preview()
          }catch(e){busy=false;pick();one('#fnMessage').before(Object.assign(document.createElement('div'),{className:'fn-warn',textContent:note(e)}))}
      });
      refresh(true)
   };
   const preview=()=>{
      const q=prepared;
      const skips={no_direct:t('没有直排分区','No direct catchment'),ambiguous_outlet:t('出口编号有歧义','Ambiguous outlet'),
       protected:t('直排分区不可改','Direct zone protected'),no_seed:t('没有可拆分的组合','No mixed layout'),
       no_local_seed:t('直排分区不在所选组合内','No selected layout treats the direct zone'),
       capacity:t('容量受限','Area constraint'),unchanged:t('直排部分没有变化','Direct allocation unchanged'),
       duplicate:t('布局重复','Duplicate layout'),placement:t('无法完整落位','Space unavailable'),
       min_piece:t('单块不足','Part too small')};
      screen('pick',t('开始前核对计算量','Review before running'),node+'   /   '+ctx.events+t(' 场雨',' storms'),
        '<div class="fn-budget"><div><small>'+t('运行引擎最多','Up to')+'</small><strong>'+q.total+t(' 次',' runs')+'</strong></div><div><small>'+
        t('本地空间预估','Estimated disk space')+'</small><strong>'+q.mib+' MiB</strong></div><div><small>'+t('水力上限 / 保存间隔（秒）','Routing limit / report interval (s)')+
        '</small><b>'+q.steps.map(([r,p])=>r+' / '+p).join('　·　')+'</b></div></div>'+
        '<p>'+t('每场独立计算现状和全部初选方案。新增分配一旦未达标就提前停止，其余格标为未算。','Rerun the reference and selected layouts for every storm. New allocations stop at their first failure. Remaining trials are marked untested.')+'</p>'+
        '<div class="fn-list">'+q.layouts.map((r,i)=>'<div><b>'+tag(i)+' · '+(r.origin==='refine'?t('重分','New'):t('初选','Initial'))+'</b><span>'+r.zones.map(measure).join('　/　')+'</span><small>'+f(r.area)+' m²</small></div>').join('')+'</div>'+
        (q.skipped.length?'<div class="fn-warn">'+t('未新增的原因　','Not generated　')+Array.from(new Set(q.skipped)).map(k=>skips[k]||t('约束不符','Constraint')).join(' · ')+'</div>':'')+
        '<p class="fn-quiet">'+t('按实际占地取两位小数显示。计算在独立副本内完成，不替换当前工程。','Areas shown to two decimals. This check works with copies and preserves the original project.')+'</p>',
        button('edit',t('返回调整','Edit'))+button('start',t('开始复核','Run checks'),true));
      bind('edit',pick);bind('start',run);
      message(ceiling==null?t('保留原目标与溢流筛查。','Original targets and flood checks apply.'):t('节点峰值上限 ','Node ceiling ')+ceiling+' '+ctx.unit)
   };
   const loadLast=async()=>{
      const p=await read('last',{key:last});show(p)
   };
   const run=async()=>{
      const key=prepared.key;busy=true;
      screen('begin',t('逐场复核方案','Checking each storm'),node,
        '<progress max="'+prepared.total+'" value="0"></progress><p id="fnProgress"></p><p class="fn-quiet">'+
        t('每组步长都有独立现状。计算期间可以停止，未完成的结果不会用于选案。','Each setting has its own reference. You can stop without using incomplete checks.')+'</p>',button('stop',t('停止计算','Stop')));
      bind('stop',async()=>{find('stop').disabled=true;message(t('正在停止…','Stopping…'));await data('cancel',{key})});
      let waiting=false;
      const tick=async()=>{
         if(waiting)return;waiting=true;
         try{
           const p=await data('progress',{key});
           if(p?.stage==='running'&&one('#fnProgress')){
              one('progress').value=p.done+p.skipped;
              const n=prepared.layouts.findIndex(v=>v.id===p.layout);
              one('#fnProgress').textContent=(n<0?t('现状','Reference'):t('方案 ','Layout ')+tag(n))+'　/　'+t('降雨 ','Storm ')+p.event+'　/　'+p.route+' s · '+p.step+' s';
              message(t('已算 ','Ran ')+p.done+'　·　'+t('跳过 ','Skipped ')+p.skipped+'　/　'+p.total)
           }
         }catch{}finally{waiting=false}
      };
      const timer=setInterval(tick,430);
      try{
         const p=await read('run',{key});busy=false;
         if(p.cancelled){pick();one('#fnMessage').before(Object.assign(document.createElement('p'),{className:'fn-warn',textContent:t('已停止。本轮没有替换上次完整结果。','Stopped. Previous completed checks retained.')}));return}
         last=key;show(p)
      }catch(e){error(e)}finally{clearInterval(timer)}
   };
   function mapOf(o){
      const rings=proof.map.rings;let l=Infinity,r=-Infinity,lo=Infinity,hi=-Infinity;
      Object.values(rings).forEach(points=>points.forEach(([x,y])=>{l=Math.min(l,x);r=Math.max(r,x);lo=Math.min(lo,y);hi=Math.max(hi,y)}));
      const scale=Math.min(278/(r-l||1),142/(hi-lo||1));
      const shape=(pts,cls,hint)=>'<polygon class="'+cls+'" points="'+pts.map(([x,y])=>(150+(x-(r+l)/2)*scale).toFixed(2)+','+(80-(y-(hi+lo)/2)*scale).toFixed(2)).join(' ')+'"><title>'+esc(hint)+'</title></polygon>';
      const areas=new Set(o.rows.map(z=>z.id));
      const coord=pins.rows('COORDINATES').find(a=>a[0].toLowerCase()===node.toLowerCase());
      let marker='';
      if(coord){
         const x=150+(+coord[1]*proof.map.scale-(r+l)/2)*scale, y=80-(+coord[2]*proof.map.scale-(hi+lo)/2)*scale;
         if(x>5&&x<295&&y>5&&y<155){
             const right=x<220,dy=y>39?-22:26;
             marker='<g transform="translate('+x+','+y+')"><path d="M0 0 l'+(right?'24':'-24')+' '+dy+'" stroke="#a84119" stroke-width="1.4"/><circle r="5.7" fill="#bf451a" stroke="white" stroke-width="1.8"/><text y="'+(dy+4)+'" x="'+(right?27:-27)+'" text-anchor="'+(right?'start':'end')+'" font-size="13" font-weight="bold" fill="#a53b13" stroke="white" stroke-width="3" paint-order="stroke">'+esc(node.length<7?node:node.slice(0,5)+'…')+'</text></g>'
         }
      }
      return '<svg class="fn-map" viewBox="0 0 300 160">'+Object.entries(rings).map(([k,p])=>shape(p,areas.has(k)?'fn-offer':'',k)).join('')+
         proof.map.exclusions.map(p=>shape(p,'fn-exclude',t('禁改区','Protected'))).join('')+
         o.layout.rows.map(z=>z.parts.map(p=>shape(p.xy,'fn-'+z.kind,z.id+' · '+f(p.area_m2)+' m²')).join('')).join('')+marker+'</svg>'
   }
   const ambiguous=n=>({ok:t('通过','Pass'),target:t('未达目标','Missed target'),worse:t('径流增大','Runoff rose'),no_gain:t('改善不明','No clear gain'),flooding:t('溢流触发','Flood flag')})[n]||n;
   function show(p){
      report=p;node=p.node;ceiling=p.ceiling;
      view=Math.max(0,p.options.findIndex(x=>x.id===p.default));step=p.settings.length-1;
      const sub=p.node+'  /  '+p.summary.paired_count+' / '+(p.options.length*p.events.length*p.settings.length)+t(' 组对照　·　跳过 ',' pairs　·　skipped ')+p.skipped;
      screen('result',lesson?t('练习 05 · 溪畔社区的七个候选','Study 05 · Seven Brookside layouts'):t('哪些方案经得起复核？','Which layouts held up?'),sub,
         '<div id="fnSummary"></div><div class="fn-panels"><nav id="fnCards"></nav><main id="fnBody"></main><aside id="fnSide"></aside></div>',
         lesson?button('files',t('练习目录','Study files'))+button('compare',t('两案对读','Compare pair'))+button('worked',t('04 改绘详图','04 · Terrain detail'))+button('trial',t('打开试算副本','Open trial copy'),true):
         button('again',t('修改复核条件','Edit check'))+(p.summary.items.filter(r=>!r.missing.length).length>1?button('compare',t('两案对读','Compare pair')):'')+button('site',t('三维落位与回传','3D exchange'))+button('locate',t('打开目录','Show folder'))+button('save',t('导出图纸与全部 INP','Export sheets + INPs'),true));
      if(find('locate'))find('locate').hidden=true;
      if(lesson){
         const request=(action,opt={})=>api('focusSample',{action,...opt});
         bind('files',async()=>{try{await request('folder')}catch(e){message(note(e))}});
         bind('worked',()=>window.PlacementDetail({count:1,t,fmt:x=>f(x,2),trigger:find('worked'),
            action:(k,title)=>'<button type="button" class="ad-button" id="ad'+k+'">'+title+'</button>',
            op:(_,query)=>request('detail',query)}));
         bind('trial',async()=>{
            const number=view+1;
            busy=true;all('button').forEach(b=>b.disabled=true);
            try{
                const copy=await request('copy',{number});
                busy=false;shut();
                const action=t('打开练习副本','Open trial copy');
                const confirmed=await modal(action+'  /  '+tag(number-1),
                    '<p>'+t('将打开原雨与原时间设置下的教学模型。当前案仍需核查收敛与观测，图形改绘不写入水文参数。请另存试算结果。','This teaching copy uses original rainfall and timing. Check convergence and observations. Moving the drawing does not change hydraulic inputs. Save your work separately.')+'</p><p>'+t('不会写入原文件。切换后可撤销恢复之前的输入，模拟结果需要重算。','Your file stays unchanged. Undo restores the previous input. Run the simulation again for results.')+'</p>',action);
                if(!confirmed){await open({...proof,lesson:{...lesson,default:p.options[view].id}});return}
                if(running||changingBranch||savingInp)throw Error(t('请先完成当前任务。','Finish the current task first.'));
                changingBranch=true;$('#app').inert=true;
                try{
                   await api('detachDraft');cart.reset();adoptCopy(copy);navigate('map');
                   toast(t('教学副本已打开。可撤销恢复先前输入。','Study copy opened. Undo to recover previous input.'))
                }finally{changingBranch=false;$('#app').inert=false}
            }catch(e){if(dead)toast(note(e),true);else message(note(e))}
            finally{busy=false;if(!dead){all('button').forEach(b=>b.disabled=false);checkSite()}}
         })
      }
      const n=k=>tag(p.options.findIndex(r=>r.id===k));
      const passes=p.summary.items.filter(r=>!r.rejected.length&&!r.missing.length);
      const rev=p.reversals[0],first=rev?.reversals.find(x=>x.kind==='routing')||rev?.reversals[0];
      const turn=x=>x.route+' / '+x.step+' s　'+delta(x.delta);
      const ready=passes.filter(r=>['consistent','review'].includes(r.status));
      const advice=!passes.length?t('没有方案通过所有条件。选一案，再定位未通过项。','No layout passed every check. Select one and jump to a failure.'):
        !ready.length?t('达到筛查门槛，仍无法确认这口井有改善。','Thresholds met, but a benefit at this node is unconfirmed.'):
        t('初步比较，仍需复核步长、收敛性和现场观测。','Preliminary only. Verify time steps, convergence and observations.');
      one('#fnSummary').innerHTML='<strong>'+passes.length+' / '+p.options.length+t(' 案满足全部硬指标',' met all thresholds')+'</strong>'+
        (rev?'<span class="fn-bad">'+t('排序改变。','Order changes. ')+n(rev.a)+' − '+n(rev.b)+t(' 的最高溢流峰差　',' max flood Δ　')+turn(first.left)+' → '+turn(first.right)+' '+p.unit+'</span>':
          '<span>'+advice+'</span>');
      one('#fnCards').innerHTML=p.options.map((o,i)=>{
         const r=p.summary.items[i],done=p.data.filter(v=>v.layout===o.id),passed=done.filter(v=>v.result.passed);
         const split=o.rows.length<=2?o.rows.map(z=>f(z.area_m2,Math.abs(z.area_m2-Math.round(z.area_m2))<.001?0:2)).join(' + ')+' m²':f(o.area_m2)+' m²';
         return '<button type="button" data-case="'+i+'" title="'+o.id+'"><b>'+tag(i)+'　'+esc(o.rows.slice(0,3).map(z=>z.id).join(' + '))+(o.rows.length>3?' …':'')+'</b><small>'+split+' · '+(o.origin==='refine'?t('重分','Adjusted'):t('初选','Initial'))+'</small><span><em class="'+(r.status==='consistent'?'':'fn-bad')+'">'+states(r.status)+'</em>'+passed.length+' / '+(p.events.length*p.settings.length)+'</span></button>'
      }).join('');
      all('[data-case]').forEach(b=>b.onclick=()=>{
         view=+b.dataset.case;step=p.settings.length-1;
         const row=p.summary.items[view];
         if(row.missing.length&&row.rejected.length){
             const [r,s]=row.rejected[0];step=p.settings.findIndex(([x,y])=>x===r&&y===s)
         }
         draw(true)
      });
      bind('again',pick);
      bind('compare',compare);bind('site',spatial);
      bind('locate',async()=>{try{await read('locate',{key:last})}catch(e){message(note(e))}});
      bind('save',async()=>{
         busy=true;all('button').forEach(b=>b.disabled=true);
         message(t('请选择文件夹。将写入全部复算资料。','Choose a folder for all trial files.'));
         try{
            const out=await read('save',{key:last,lang,id:p.options[view].id});
            message(out?t('已导出 ','Saved ')+out.name:t('已取消','Cancelled'));
            if(out)find('locate').hidden=false
         }catch(e){message(note(e))}
         finally{busy=false;all('button').forEach(b=>b.disabled=false);checkSite()}
      });
      draw(true);
      if(!lesson)message(t('各案仅供比较，不能直接作为工程结论。','For comparison only. No engineering approval.'))
   }
   function compare(){
      const p=report, prior=[view,step,cell];
      const complete=p.summary.items.map((r,i)=>({...r,i})).filter(r=>!r.missing.length);
      const ranked=complete.slice().sort((a,b)=>a.rejected.length-b.rejected.length);
      const first=complete.find(r=>r.i===view)||ranked[0];
      const flip=p.reversals.find(ab=>ab.a===first.layout||ab.b===first.layout);
      const next=ranked.find(r=>flip&&r.i!==first.i&&[flip.a,flip.b].includes(r.layout))||ranked.find(r=>r.i!==first.i);
      const pick=(id,x)=>'<select aria-label="'+id+'" id="fnPair'+id+'">'+complete.map(r=>'<option value="'+r.i+'" '+(r.i===x.i?'selected':'')+'>'+id+'　'+tag(r.i)+'　'+esc(p.options[r.i].rows.map(z=>z.id).join(' + '))+' · '+states(r.status)+'</option>').join('')+'</select>';
      screen('pick',t('换一个水力步长，结论会变吗？','Does the ranking change with the step?'),
           p.node+'  /  '+p.events.length+t(' 场雨',' storms')+'  /  '+p.unit,
           '<div class="fn-pair">'+pick('A',first)+pick('B',next)+'</div><div id="fnDuo"></div>',button('return',t('回到复核','Back to results')));
      const back=([v,s,c])=>{show(p);view=v;step=s;cell=c;draw();one('#fnBody').scrollTop=0};
      bind('return',()=>back(prior));
      const a=one('#fnPairA'),b=one('#fnPairB');
      const paint=()=>{
        const ids=[+a.value,+b.value];
        const panels=ids.map(i=>p.summary.items[i]);
        const same=ids[0]===ids[1];
        if(same){one('#fnDuo').innerHTML='<p class="fn-warn">'+t('请选两个不同的完整方案。','Choose two different complete layouts.')+'</p>';return}
        const peaks=p.settings.map(([x,y],s)=>{
           const source=panels.map(r=>r.peaks.find(z=>z.route===x&&z.step===y));
           const [l,r]=source;
           const diff=l.peak-r.peak;
           const row=source.map((v,j)=>{
              const storm=p.data.find(q=>q.route===x&&q.step===y&&q.layout===panels[j].layout&&q.result.to_node===v.peak).event;
              return '<button data-origin="'+ids[j]+'-'+s+'-'+storm+'">'+rate(v.peak)+'<small>'+esc(title(p.events[storm]))+' ↗</small></button>'
           });
           const sign=Math.abs(diff)<=quantum()+1e-8?0:Math.sign(diff);
           return {sign,html:'<div><span>'+x+' / '+y+' s</span><span>'+rate(l.original)+'</span>'+row.join('')+'<b>'+delta(diff)+'</b><span>'+(!sign?t('难区分','Unclear'):sign>0?'B · '+tag(ids[1]):'A · '+tag(ids[0]))+'</span></div>'}
        });
        const change=peaks.some(x=>x.sign>0)&&peaks.some(x=>x.sign<0);
        const clear=peaks.every(x=>x.sign);
        const status=change?t('较低峰值的方案随设置改变。','Lower peak switches with settings.'):
          peaks.length===1?t('只有一组设置，无法判断变化。','Only one setting.'):
          !clear?t('至少一组差值接近报告精度。','At least one pair is close to report precision.'):
          t('本次设置中，峰值高低次序一致。','Same peak order in these checks.');
        const details=ids.map((idx,j)=>{
           const o=p.options[idx],z=p.data.filter(q=>q.layout===o.id).map(q=>q.result.cell);
           const low=k=>z.every(v=>Number.isFinite(v[k]))?f(Math.min(...z.map(v=>v[k])),4)+'%':'—';
           return '<div><b>'+['A','B'][j]+' · '+tag(idx)+'</b>　'+o.rows.map(q=>measure({...q,kind:q.method||o.kind})).join('　')+
             '<small>'+t('最低地表削峰率 ','Min runoff peak drop ')+low('peak_pct')+t('　最低减量下限 ','　Min volume bound ')+low('lower_pct')+'</small></div>'
        });
        one('#fnDuo').innerHTML='<div class="fn-pair">'+details.join('')+'</div>'+
           '<p>'+t('逐行对比同一设置下的各场最大溢流峰值。点 A 或 B 的数值，可查看对应雨场。','Each row compares maxima across storms at one setting. Select a value under A or B to trace the storm.')+'</p>'+
           '<div class="fn-duo-table"><div><span>'+t('水力 / 保存','Route / save')+'</span><span>'+t('现状','Base')+'</span><span>A · '+tag(ids[0])+'</span><span>B · '+tag(ids[1])+'</span><span>A − B</span><span>'+t('峰值较低','Lower')+'</span></div>'+
           peaks.map(z=>z.html).join('')+'</div><p class="fn-warn"><b>'+status+'</b> '+
           t('各列最大值可能来自不同场雨。差值绝对值 ≤ '+quantum()+' 时不判高低。还要核对超限、收敛与实测，不能直接据此定案。',
             'Maxima can come from different storms. Absolute differences ≤ '+quantum()+' are unresolved. Check thresholds, convergence and observations before deciding.')+'</p>';
        all('[data-origin]').forEach(b=>b.onclick=()=>back(b.dataset.origin.split('-').map(Number)))
      };
      a.onchange=b.onchange=paint;paint()
   }
   function checkSite(){
      const status=report.summary.items[view].status,ok=status==='review'||status==='consistent';
      if(lesson){
          find('trial').disabled=!ok;
          message(ok?t('仅供练习，打开副本后需另存。','Study only. Save the copy separately.'):t('仅 04 与 07 可打开配对查全的练习副本。','Select 04 or 07 to open a screened study copy.'));
          return
      }
      find('site').disabled=!ok;
      find('site').title=ok?t('另存模型并校核改绘','Issue models or check a redraw'):t('需完整满足所有硬指标才能进入空间复查。','Only layouts meeting all thresholds can enter terrain review.')
   }
   async function spatial(){
      const p=report,o=p.options[view],id=o.id;
      const sourceView=view,sourceStep=step,sourceCell=cell;
      const back=()=>{show(p);view=sourceView;step=sourceStep;cell=sourceCell;draw()};
      const send=(op,values={})=>read(op,{key:last,lang,id,...values});
      busy=true;
      screen('begin',t('正在匹配场地…','Checking terrain…'),id.slice(0,8),'','');
      let cfg;
      try{cfg=await send('siteInfo')}catch(e){error(e);return}
      busy=false;
      const pos=cfg.ids.length>3?[id]:cfg.ids;
      const ids=pos.map(k=>tag(p.options.findIndex(q=>q.id===k)));
      const mode=(k,n,yes)=>yes?'<option value="'+k+'">'+n+'</option>':'';
      const format=(k,n,yes)=>'<label><input type="checkbox" id="'+k+'" '+(yes?'checked':'disabled')+'>'+n+(!yes?t('（未定位）',' (not found)'):'')+'</label>';
      screen('pick',t('把待核方案带回原场地','Return layouts to their source terrain'),tag(view)+'  /  '+p.node+'  /  '+id.slice(0,8),
        '<div class="fn-site"><p>'+t('匹配同一场地的三角网，把措施轮廓贴到真实模型高程。三维编号与本次复核的对应关系如下。','Drape the footprints onto the source TIN. Each 3D number corresponds to a check number.')+'</p>'+
        '<div class="fn-list">'+pos.map((k,j)=>'<div><b>3D '+tag(j)+' → '+ids[j]+'</b><span>'+esc(p.options.find(q=>q.id===k).rows.map(z=>z.id).join(' + '))+'</span><small>'+k.slice(0,8)+(id===k?t(' · 显示',' · active'):'')+'</small></div>').join('')+'</div>'+
        '<label>'+t('场地来源','Terrain source')+'<select id="fnOrigin">'+mode('recent',t('本次导出的底模','Latest terrain export'),cfg.recent)+mode('demo',t('随附的溪畔社区底模','Bundled Brookside terrain'),cfg.demo)+mode('folder',t('选择含 Link.json 的原 Design 目录','Original Design folder with Link.json'),true)+'</select></label>'+
        '<div class="fn-formats">'+format('fnSKP','SketchUp · SKP',cfg.skp)+format('fnBL','Blender · BLEND',cfg.blend)+'</div>'+
        '<p>'+t('先输出模型，在另存的副本中只改所选方案 XY 轮廓。须保持分区、措施、分块、面积与单元数。改绘回来后检查标高、坡度和净距。','Export first. Change only the selected XY outline in a copy. Keep zones, methods, parts, area and unit counts. Check elevation, grade and clearance on return.')+'</p>'+
        '<p class="fn-warn">'+t('本次只复查空间位置。移位不改变原来的 SWMM 参数，不代表水文效果已经更新。输出包含分层 PSD。','Spatial review only. Moving a footprint does not update hydraulic parameters or results. Includes layered PSD.')+'</p></div>',
        button('return',t('返回复核','Back'))+button('resume',t('重联旧包','Relink package'))+(cfg.can_read?button('editSite',t('读入改绘','Read edit')):'')+button('send',t('输出模型','Export models'),true));
      bind('return',back);
      const execute=async op=>{
          const values={skp:one('#fnSKP').checked,blend:one('#fnBL').checked,origin:one('#fnOrigin').value};
          if(!values.skp&&!values.blend){message(t('先在场地模型页指定可用软件。','Locate an application in 3D Site.'));return}
          busy=true;all('button,input,select').forEach(b=>b.disabled=true);
          message(op==='siteResume'?t('选择原落位目录、模型副本和输出位置。','Choose original placement, edited file, then destination.'):op==='siteEdit'?t('选择模型副本和输出位置。','Choose edited copy and destination.'):t('请选择输出位置。','Choose a destination.'));
          try{
             const a=await send(op,values);
             busy=false;
             if(!a){message(t('操作已取消。','Cancelled.'));return}
             const line=(l,v)=>'<div><b>'+l+'</b><span>'+v+'</span><small></small></div>';
             screen('pick',a.review?t('已复查改绘位置','Revised placement checked'):t('已输出空间复核包','Terrain review exported'),id.slice(0,8),
               '<p>'+esc(a.name)+'</p><div class="fn-list">'+line(t('场地高程','Terrain Z'),f(a.min_z,3)+' – '+f(a.max_z,3)+' m')+
               line(t('最大坡度','Max grade'),f(a.slope,3)+'%')+line(t('最小净距','Clearance'),(a.review?f(a.prior,3)+' → ':'')+f(a.clearance,3)+' m')+
               (a.review?line(t('改动分块','Parts moved'),a.review.changed+' / '+a.review.parts)+line(t('平面面积差','Area Δ'),signed(a.review.area_delta_m2,6)+' m²'):'')+
               '</div><p class="fn-warn">'+t('节点读数仍对应原模拟。三维和 PSD 用于核对位置。','Node values refer to the original simulation. Use the models and PSD to review placement.')+'</p>',
               button('return',t('回到复核','Back to results'))+(a.detail_count?button('detail',t('改绘详图','Terrain details')):'')+button('more',t('继续改绘','Edit again'))+button('folder',t('打开目录','Show folder'),true));
             bind('detail',()=>window.PlacementDetail({count:a.detail_count,t,fmt:x=>f(x,2),trigger:find('detail'),
               action:(k,title)=>'<button type="button" class="ad-button" id="ad'+k+'">'+title+'</button>',
               op:(_,query)=>send('siteDetail',{name:a.name,...query})}));
             bind('return',back);bind('more',spatial);bind('folder',async()=>{try{await send('siteLocate')}catch(e){message(note(e))}})
          }catch(e){message(note(e))}
          finally{busy=false;all('button,select').forEach(b=>b.disabled=false);if(one('#fnSKP')){one('#fnSKP').disabled=!cfg.skp;one('#fnBL').disabled=!cfg.blend}}
      };
      bind('send',()=>execute('siteSend'));bind('editSite',()=>execute('siteEdit'));bind('resume',()=>execute('siteResume'))
   }
   function draw(reset=false){
      checkSite();
      const p=report,o=p.options[view],row=p.summary.items[view],chart=one('#fnBody');
      const entries=p.data.filter(v=>v.layout===o.id),[r,s]=p.settings[step];
      const scope=entries.filter(v=>v.route===r&&v.step===s);
      const get=i=>scope.find(v=>v.event===i)?.result;
      if(reset){
         const problem=scope.find(v=>!v.result.passed);
         cell=problem?.event??scope.slice().sort((a,b)=>b.result.from_node-a.result.from_node)[0]?.event??0
      }
      if(reset)chart.scrollTop=0;
      all('[data-case]').forEach((b,j)=>b.setAttribute('aria-pressed',String(j===view)));
      const complete=!row.missing.length;
      const worst=k=>complete&&entries.every(a=>Number.isFinite(a.result.cell[k]))?f(Math.min(...entries.map(a=>a.result.cell[k])),4)+'%':'—';
      const nc=Math.max(0,...entries.flatMap(a=>a.result.convergence.filter(Number.isFinite)));
      const max=complete?rate(Math.max(...entries.map(a=>a.result.to_node)))+' '+p.unit:'—';
      const field=(a,b)=>'<div><small>'+a+'</small><b>'+b+'</b></div>';
      const head='<div class="fn-values">'+field(t('最低削峰率','Min peak drop'),worst('peak_pct'))+field(t('最低减量下限','Min volume bound'),worst('lower_pct'))+field(t('最高溢流峰值','Max flood peak'),max)+'</div>';
      const steps=p.settings.map(([x,y],i)=>'<button type="button" data-time="'+i+'" aria-pressed="'+(i===step)+'">'+x+' / '+y+' s</button>').join('');
      const rows=p.events.map((e,i)=>{
         const v=get(i);
         return '<button type="button" data-event="'+i+'" aria-pressed="'+(cell===i)+'"><span>'+tag(i)+'  '+esc(title(e))+'</span><span>'+rate(v?.from_node)+'</span><span>'+rate(v?.to_node)+'</span><span class="'+(v?.difference>0?'fn-bad':v?.difference<0?'fn-good':'')+'">'+delta(v?.difference)+'</span><b class="'+(v&&!v.passed?'fn-bad':'')+'">'+(!v?t('未算','Untested'):v.exceeds?t('超上限','Above limit'):ambiguous(v.cell.reason))+'</b></button>'
      }).join('');
      chart.innerHTML=head+'<div class="fn-time"><small>'+t('水力上限 / 保存间隔','Routing / saving')+'</small><div>'+steps+'</div></div>'+
       '<div id="fnTable"><div><span>'+t('场次','Storm')+' · '+p.unit+'</span><span>'+t('现状','Base')+'</span><span>'+t('方案','Design')+'</span><span>'+t('峰值差','Peak Δ')+'</span><span>'+t('核对','Check')+'</span></div>'+rows+'</div>'+
       '<div id="fnWhy"></div>';
      all('[data-time]').forEach(b=>b.onclick=()=>{step=+b.dataset.time;draw(true)});
      all('[data-event]').forEach(b=>b.onclick=()=>{cell=+b.dataset.event;explain(get(cell));all('[data-event]').forEach(x=>x.setAttribute('aria-pressed',String(+x.dataset.event===cell)))});
      explain(get(cell));
      const clue={
        unresolved:row.peaks.every(z=>!z.original)?t('各组现状均无正溢流峰值。换一个有记录的节点，或核对现场易涝点。','No positive base peak. Try a node with flooding or verify the site observations.'):
          t('至少一组的最大降幅不超过报告末位。请核对其他节点和雨场。','At least one maximum drops by a report digit or less. Check other nodes or storms.'),
        insufficient:t('只有一种水力步长，不能判断结果对步长是否敏感。','Only one routing step. Sensitivity is unknown.'),
        unstable:t('改变时间设置后，峰值差变号或报告读数变化。先核实步长。','Changing time settings altered peak direction or report values. Review the steps.')
      }[row.status];
      one('#fnSide').innerHTML='<h3>'+tag(view)+'　'+label(o.kind)+' · '+f(o.area_m2)+' m²</h3><small class="fn-id">ID　'+o.id+'</small>'+mapOf(o)+
        (clue?'<p class="fn-warn">'+clue+'</p>':'')+
        '<div class="fn-parts">'+o.rows.map(z=>'<span class="fn-legend-'+(z.method||o.kind)+'">'+measure({...z,kind:z.method||o.kind})+'</span>').join('')+'</div>'+
        (row.rejected.length?button('jump',t('定位未通过项','Jump to failure')):'')+
        '<p>'+t('已核对 ','Checked ')+entries.length+' / '+(p.events.length*p.settings.length)+t(' 组。',' pairs.')+' '+
        (row.missing.length?t('未查全，跨组指标留空。','Incomplete. Aggregate values withheld.'):'')+'</p>'+
        (nc>0?'<p class="fn-warn">'+t('未收敛步最高占比 ','Nonconvergent steps up to ')+f(nc)+'%'+t('。需核对管网和现场数据。','. Verify network and field data.')+'</p>':'')+
        '<p class="fn-quiet">'+t('图中显示改造轮廓。井内溢流不能直接换算成地面积水深度。','Footprints only. Flood discharge does not give street depth.')+'</p>';
      bind('jump',()=>{
         const pos=row.rejected.findIndex(([a,b,i])=>a===r&&b===s&&i===cell);
         const [a,b,i]=row.rejected[(pos+1)%row.rejected.length];
         step=p.settings.findIndex(([x,y])=>a===x&&b===y);cell=i;draw();
         one('#fnWhy').scrollIntoView({block:'nearest'})
      });
      one('#fnSide').scrollTop=0
   }
   function explain(v){
      const dest=one('#fnWhy'),e=report.events[cell];
      if(!v){
          dest.innerHTML='<b>'+t('未计算','Not evaluated')+'</b><p>'+t('此案已触发停止条件。未算的格子不能当作零或通过。','This allocation stopped early. Unchecked entries are neither zero nor a pass.')+'</p>';return
      }
      const names={new:t('新增节点溢流','New node flooding'),peak:t('节点溢流峰值升高','Node peak up'),hours:t('溢流时间增加','Longer flooding'),
          pond_depth_m:t('积水深度增加','Ponded depth up'),pond_volume_m3:t('积水量增加','Ponded volume up'),volume_m3:t('节点溢流总量增加','Node volume up'),
          sampled_flood_m3:t('系统溢流采样积分增加','Sampled system volume up'),flood_loss_m3:t('系统溢流损失增加','System flood loss up'),flood_peak:t('系统采样峰值上升','Sampled peak up')};
      const precise=x=>x==null?'—':x!==0&&Math.abs(x)<.001?x.toExponential(4):String(+x.toPrecision(8));
      const amount=b=>b.reason==='sampled_flood_m3'&&b.change>0&&b.change<1?
            ' ('+(b.change<.001?f(b.change*1e6,2)+' mL':f(b.change*1e3,2)+' L')+')':'';
      const flags=v.flags.map(b=>'<p class="fn-bad">'+b.source+' · '+esc(b.node??'')+' '+names[b.reason]+'　'+(b.reason==='new'?t('未列出','Not listed'):precise(b.base))+' → '+precise(b.design)+' '+esc(b.unit===report.flow?report.unit:b.unit)+
        (b.tolerance?'　Δ '+precise(b.change)+amount(b)+t('，程序门限 ',', threshold ')+precise(b.tolerance):'')+'</p>').join('');
      dest.innerHTML='<b>'+esc(title(e))+' · '+f(e.rain_mm)+' mm　/　'+t('地表削峰 ','Runoff peak drop ')+f(v.cell.peak_pct,4)+'%　/　'+t('减量下限 ','Volume bound ')+f(v.cell.lower_pct,4)+'%</b>'+
       (v.exceeds?'<p class="fn-bad">'+(report.ceiling===0?t('零上限不允许出现节点溢流记录，包括四舍五入为零的记录。','A zero ceiling excludes any flooding record, even one rounded to zero.'):t('节点溢流超过指定限制 ','Node above ceiling ')+report.ceiling+' '+report.unit)+'</p>':'')+
       (!report.goal.volume_pct&&v.cell.lower_pct<0?'<p>'+t('未设正减量目标。程序按报告径流总量不增加筛查，减量下限含舍入影响。','No positive volume target. The screen uses reported volume. Rounding can give a negative lower bound.')+'</p>':'')+
       (e.grid?'<p>'+t('小时格点雨量不能反映小时内的短时峰值。','Hourly grids cannot capture subhourly peaks.')+'</p>':'')+
       flags+(v.flags.some(b=>b.source==='OUT')&&!v.flags.some(b=>b.source==='RPT')?'<p>'+t('仅保存时刻的系统指标触发。请核对差值量级和采样间隔。','Only sampled system values triggered this check. Review magnitude and interval.')+'</p>':'')+(v.at_resolution?'<p class="fn-bad">'+t('差值接近报告精度，不能据此判断实际风险变化。','Difference near report resolution. Verify before interpreting.')+'</p>':'')+
       '<p>'+t('表中是 RPT 内部峰值。OUT 采样检查可独立触发筛查。','RPT internal peaks above. OUT sample checks can trigger separately.')+'</p>'
   }
   screen('begin',t('读取逐场记录…','Reading reports…'),'SWMM 5.1','',button('dismiss',t('返回','Back')));
   bind('dismiss',shut);d.showModal();
   try{
      if(lesson){show(lesson);return}
      ctx=await read('nodes');if(dead)return;
      node=ctx.nodes.includes(id)?id:ctx.nodes[0];last=ctx.last;
      if(last){await loadLast();return}
      pick()
   }catch(e){error(e)}
 }
 async function study(){
   try{await open(await api('focusSample',{action:'open'}))}catch(e){toast(note(e),true)}
 }
 return {open,study}
})();
