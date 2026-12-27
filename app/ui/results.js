/* Offline result explorer for SWMM 5.1. No network requests, chart libraries or local time conversion. */
(() => {
  'use strict';
  const tone = ['#087e78','#dc782c','#406cc2','#9257ad','#ac485c','#5c8837'];
  const glyph = {
    line:'M3 3v18h18 M6 15l4-6 4 4 7-9',
    table:'M3 4h18v16H3z M3 9h18 M3 14h18 M10 9v11',
    stats:'M3 21V11h4v10z M10 21V4h4v17z M17 21V8h4v13z',
    freq:'M3 3v18h18 M6 5h3v4h3v6h4v3h5',
    scatter:'M3 3v18h18 M7 16h.5m3-4h.5m2-5h.5m3 6h.5m3-9h.5',
    profile:'M3 7l8-3 10 4v12l-10-4-8 3z M3 13l8-3 10 4 M11 4v12',
    report:'M5 3h10l4 4v14H5z M14 3v5h5 M9 12h6 M9 16h6',
    save:'M12 3v12m-5-5 5 5 5-5 M4 15v5h16v-5',
    plus:'M5 12h14 M12 5v14', next:'M9 5l7 7-7 7', prev:'M15 5l-7 7 7 7',
    event:'M3 19h18 M3 14h3l3-10 4 12 3-8 3 6h2',
    clock:'M12 3a9 9 0 1 0 .01 0 M12 7v5l3 2'
  };
  function icon(k) {
    return `<svg class="rs-icon" width="16" height="16" aria-hidden="true" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-linejoin="round" stroke-linecap="round" stroke-width="${k==='scatter'?2.6:1.8}"><path d="${glyph[k]}"/></svg>`;
  }
  const esc = s => String(s ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const opt = (value,label,sel) => `<option value="${esc(value)}"${sel?' selected':''}>${esc(label)}</option>`;
  const dot = c => `<i class="rs-dot" style="background:${c}"></i>`;
  const clamp = (v,min,max) => Math.min(max,Math.max(min,v));
  const valid = Number.isFinite;
  const fmt = (x,sig=5) => valid(x)?String(+x.toPrecision(sig)):'—';
  const cell = value => {
    // Display precision must not change a measured value, a tie or -9999 on re-import.
    if (typeof value === 'number') return Number.isFinite(value)?String(value):'""';
    let text=String(value ?? '');
    if (/^\s*[-=+@]/.test(text)) text="'"+text;
    return '"'+text.replaceAll('"','""')+'"';
  };
  function summary(arr) {
    let mean=0, m2=0, n=0, lo=Infinity, hi=-Infinity, peak=0;
    const samples=[];
    arr.forEach((v,i)=>{
      if (!valid(v)) return;
      if (v>hi) { peak=i; hi=v; }
      lo=Math.min(lo,v);
      const d=v-mean; mean+=d/++n; m2+=d*(v-mean);
      samples.push(v);
    });
    samples.sort((a,b)=>a-b);
    const q = p => {
      if (!n) return null;
      const i=p*(n-1),j=Math.floor(i);
      return samples[j]+(samples[Math.ceil(i)]-samples[j])*(i-j);
    };
    return {peak,lo:n?lo:null,hi:n?hi:null,n,avg:n?mean:null,sd:n?Math.sqrt(Math.max(0,m2/n)):null,q,samples};
  }
  function graph(inp,meta) {
    const node = new Map(meta.ids.node.map((key,i)=>[key.toUpperCase(),{id:key,p:meta.props.node[i],edges:[]}]));
    const link = new Map(meta.ids.link.map((key,i)=>[key.toUpperCase(),{id:key,p:meta.props.link[i]}]));
    const pipes=[];
    let group='';
    for(const line of inp.split(/\r?\n/)) {
      const r=line.split(';')[0].trim().toUpperCase();
      if(r.startsWith('[')) {group=r.replace(/[\[\]]/g,'');continue;}
      if(!r||group!=='CONDUITS') continue;
      const [id,a,b]=r.split(/\s+/), from=node.get(a), to=node.get(b), l=link.get(id);
      if(!from||!to||!l||!(l.p[4]>0))continue;
      const pipe={...l,from,to};
      from.edges.push(pipe);
      pipes.push(pipe);
    }
    // Breadth-first traversal. Length is used for chainage only.
    function paths(a) {
      const start=node.get(a.toUpperCase());
      if(!start) return {to:[],path:()=>[]};
      let q=[start],seen=new Map([[start.id,null]]);
      for(let i=0;i<q.length;i++) for(const e of q[i].edges) {
        if(!seen.has(e.to.id)) {seen.set(e.to.id,e);q.push(e.to);}
      }
      function path(id) {
        const route=[];
        for(let e=seen.get(id);e;e=seen.get(e.from.id)) route.push(e);
        return route.reverse();
      }
      return {to:q.slice(1).map(n=>n.id),path};
    }
    return {node,starts:Array.from(node.values()).filter(x=>x.edges.length).map(x=>x.id),paths};
  }
  function mount(root,{meta:m,api,lang='zh',report='',inp='',focus=null,isolated=false,selectionHost=null}) {
    const zh=lang!=='en',t=(z,e)=>zh?z:e;
    const kinds={sys:t('全系统','System'),sub:t('子汇水区','Subcatchment'),node:t('节点','Node'),link:t('管段','Link')};
    const tabs={
      line:t('过程线','Time series'),table:t('数据表','Table'),stats:t('统计','Statistics'),event:t('事件','Events'),
      freq:t('超越频率','Exceedance'),scatter:t('散点图','Scatter'),profile:t('纵剖面','Profile'),report:t('运行报告','Report')
    };
    const dom=document.createElement('div');
    dom.className='rs-view';
    root.replaceChildren(dom);
    dom.innerHTML='<div class="rs-tabs"></div><div class="rs-body"><div class="rs-side"></div><div class="rs-main"></div></div>';
    const $=s=>dom.querySelector(s), side=$('.rs-side'), main=$('.rs-main');
    const fg=window.Flow7Figures,styles={},sides=new WeakMap();
    let redraw=null,pieIndex=0;
    let pane=m?.geometryOnly?'profile':m?'line':'report', serial=0, resize=null, profileGraph=null, customPipes=null, station='', end='', index=0;
    let picks=[], first=0,last=m?m.n-1:0, threshold=0, gap=0, grouped='time', reportSection='';
    const defaults = {sub:4,node:0,link:0,sys:4};
    const pick=(k,id,v)=>({kind:k,id:m.ids[k].includes(id)?id:m.ids[k][0],var:m.vars[k][v]?+v:defaults[k]});
    if(m&&!m.geometryOnly) {
      const k=focus&&m.ids[focus.kind]?.length?focus.kind:'sys';
      picks.push(pick(k,focus?.id,focus?.var ?? (k==='sys'&&!m.ids.sub.length?9:defaults[k])));
    }
    const epoch = m?Date.parse(m.start+'Z'):0;
    function stamp(i) {
      return new Date(epoch+i*m.step*1000).toISOString().slice(0,19).replace('T',' ');
    }
    function short(i) {
      const s=stamp(i);
      if((last-first)*m.step>86400*3)return s.slice(5,16);
      if(stamp(first).slice(0,10)!==stamp(last).slice(0,10))return s.slice(5,16);
      return s.slice(11,m.step%60===0?16:19);
    }
    const variable=p=>m.vars[p.kind][p.var];
    const title=p=>(p.kind==='sys'?kinds.sys:p.id)+' · '+variable(p)[zh?'zh':'en'];
    const unit=p=>variable(p).unit;
    const targetSeries=p=>({kind:p.kind,id:p.id,code:variable(p).code,
      zh:variable(p).zh,en:variable(p).en,unit:unit(p)});
    const obsLabel=(p,field)=>(field.synthetic?t('教学观测','Synthetic Observed'):t('实测','Observed'))+' ('+unit(p)+')';
    const obsHeading=(p,field)=>FieldCSV.tagged(obsLabel(p,field),targetSeries(p),field);
    const desc=p=>title(p)+' ('+unit(p)+')';
    const card=(k,v)=>`<div class="rs-card">${esc(k)}<b>${esc(v)}</b></div>`;
    const warn=e=>{
      const line=document.createElement('div');line.className='rs-warn';
      line.textContent=String(e.message||e);
      main.prepend(line);
    };
    function save(name,text,ext='csv') {
      if(ext==='csv'&&observation&&['SWMM-line','SWMM-table','SWMM-Paired'].includes(name)&&
          (last-first+1>500000||new TextEncoder().encode(text).length+3>16*1024*1024)){
        warn(t('此表超出观测导入上限。需重读时请缩短选定时段，分段导出。','This table exceeds observation import limits. Export smaller date windows to re-import.'));
      }
      return Promise.resolve(api('saveText',{name:name+'.'+ext,text,ext})).catch(warn);
    }
    function controls(heading,note='',csv=null) {
      main.innerHTML=`<div class="rs-row"><div><div class="rs-title">${esc(heading)}</div><div class="rs-note">${esc(note)}</div></div><div class="rs-spacer"></div><div class="rs-row rs-export">${csv?`<button class="rs-action rs-csv">${icon('save')}${t('导出 CSV','Export CSV')}</button>`:''}</div></div><div class="rs-content"></div>`;
      if(csv&&$('.rs-match'))arrangePairTools();
      if(csv) $('.rs-csv').onclick=()=>save('SWMM-'+pane,csv().map(row=>row.map(cell).join(',')).join('\r\n'));
      if(csv)fg?.attach($('.rs-export'),main,csv,[heading,note].filter(Boolean).join(' · '),api);
      return $('.rs-content');
    }
    function showCards(items) {
      $('.rs-content').insertAdjacentHTML('beforebegin','<div class="rs-cards">'+items.map(a=>card(...a)).join('')+'</div>');
    }
    function nav() {
      $('.rs-tabs').innerHTML=Object.entries(tabs).filter(([k])=>m?.geometryOnly?k==='profile':m?(!isolated||!['profile','report'].includes(k)):k==='report').map(([k,v])=>`<button data-tab="${k}" aria-pressed="${k===pane}">${icon(k)}${v}</button>`).join('');
      $('.rs-tabs').querySelectorAll('button').forEach(b=>b.onclick=()=>{
        pane=b.dataset.tab;
        if(pane==='scatter'&&picks.length<2)addSeries(false);
        render();
      });
    }
    function addSeries(same=true) {
      const a=picks[0], ids=m.ids[a.kind];
      const id=ids.find(id=>!picks.some(p=>p.kind===a.kind&&p.id===id&&p.var===a.var));
      const i=m.vars[a.kind].findIndex((v,i)=>(!same||v.unit===unit(a))&&!picks.some(p=>p.kind===a.kind&&p.id===a.id&&p.var===i));
      if(id)picks.push(pick(a.kind,id,a.var));
      else if(i>=0)picks.push(pick(a.kind,a.id,i));
      else picks.push(pick(a.kind,a.id,a.var));
    }
    function draftSelection(){
      const name=pane,ticket=serial,original=styles[name]||fg.initial(m,name);
      const items=picks.slice(0,name==='line'?6:2).map((p,slot)=>({
        ...p,slot,axis:sides.get(p)||'',legend:name==='line'?original.lines[slot].name:''
      }));
      fg.seriesSelection({mode:name,owner:dom,m,inp,
        title:name==='line'?t('设置整张过程线图','Time series settings'):t('设置散点图','Scatter settings'),
        model:{begin:first,end:last,items,elapsed:selectionHost?.elapsed()||false},
        canElapsed:name==='line'&&!!selectionHost?.clock,
        active:()=>name===pane&&ticket===serial&&(!selectionHost||selectionHost.active()),
        commit:x=>{
          const next=x.items.map(o=>pick(o.kind,o.id,o.var));
          const updated=fg.validate(original);
          if(name==='line'){
            const fresh=fg.initial(m,name);
            const reorder=x.items.some((o,i)=>o.slot!==i);
            const changed=reorder||next.length!==items.length||next.some((p,i)=>desc(p)!==desc(picks[i])||items[i].axis!==x.items[i].axis);
            if(changed){updated.title='';updated.axes.forEach(a=>{a.min=a.max=a.step=a.name=''})}
            else if(first!==x.begin||last!==x.end)updated.axes[0].min=updated.axes[0].max='';
            updated.lines=fresh.lines.map((fallback,i)=>{
              const o=x.items[i];
              if(!o)return fallback;
              const old=updated.lines[o.slot];
              const same=old&&desc(next[i])===desc(picks[o.slot]);
              return {...(old||fallback),name:o.legend,hide:same?old.hide:false};
            });
            // The next render reconstructs observation tags from the new
            // primary object. Never attach a previous station's display name.
            updated.tags=next.map(desc);
          }else{
            if(next.some((p,i)=>desc(p)!==desc(picks[i]))){
              updated.title='';updated.lines[0].name='';
              updated.axes.forEach(a=>{a.name=a.step=a.min=a.max=''});
            }
          }
          x.items.forEach((o,i)=>sides.set(next[i],o.axis));
          picks=next;first=x.begin;last=x.end;styles[name]=updated;
          selectionHost?.commit(first,last,x.elapsed);render();
        }
      });
    }
    function pickers(selected) {
      let html='';
      const byObject=pane==='table'&&grouped!=='time';
      const more=['line','table','freq','stats'].includes(pane)&&!byObject;
      if(fg?.seriesSelection&&!isolated&&(pane==='line'||pane==='scatter'))
        html+='<button type="button" class="rs-wide fg72launch">'+t('整窗设置…','Edit selection…')+'</button>';
      if(pane==='table')html+=`<label>${t('显示方式','View')}<select class="rs-mode">${opt('time',t('按时间','By time'),grouped==='time')}${opt('objects',t('按对象','By object'),grouped==='objects')}${opt('bars',t('对象排行图','Object ranking'),grouped==='bars')}</select></label><br>`;
      selected.forEach((p,i)=>{
        const ids=m.ids[p.kind];
        html+=`<div class="rs-pick"><div class="rs-row"><strong>${dot(tone[i])} ${pane==='scatter'?(i?'Y':'X')+t(' 轴',' axis'):t('序列 ','Series ')+(i+1)}</strong>${more&&picks.length>1?`<button class="rs-close" title="${t('移除序列','Remove series')}">×</button>`:''}</div>
          <label>${t('对象类型','Type')}<select data-field="kind">${Object.keys(kinds).filter(k=>m.ids[k].length).map(k=>opt(k,kinds[k],k===p.kind)).join('')}</select></label>
          ${p.kind==='sys'||byObject?'':`<label>${t('对象编号','Object ID')}<select data-field="id">${ids.map(id=>opt(id,id,id===p.id)).join('')}</select></label>`}
          <label>${t('结果变量','Variable')}<select data-field="var">${m.vars[p.kind].map((v,k)=>opt(k,v[zh?'zh':'en']+' ('+v.unit+')',k===p.var)).join('')}</select></label>
          ${more&&(picks.length>1||['line','freq'].includes(pane))?`<div class="rs-sort7">${['line','freq'].includes(pane)?`<select title="${t('纵轴','Y axis')}" class="rs-yaxis7">${['', 'left','right'].map((k,j)=>opt(k,[t('自动轴','Auto axis'),t('左轴','Left axis'),t('右轴','Right axis')][j],(sides.get(p)||'')===k)).join('')}</select>`:''}
          <button data-sort="-1" ${i?'':'disabled'} title="${t('上移序列','Move up')}">↑</button><button data-sort="1" ${i+1<picks.length?'':'disabled'} title="${t('下移序列','Move down')}">↓</button></div>`:''}
        </div>`;
      });
      if(more&&picks.length<6)html+=`<button class="rs-wide rs-add">${icon('plus')}${t('增加对比序列','Compare series')}</button>`;
      if(!byObject)html+=`<br><br><details ${first||last<m.n-1?'open':''}><summary>${t('分析时间范围','Time range')}</summary>
        <label>${t('开始时刻','From')}<input type="datetime-local" step="1" class="rs-from" value="${stamp(first).replace(' ','T')}"></label>
        <label>${t('结束时刻','To')}<input type="datetime-local" step="1" class="rs-to" value="${stamp(last).replace(' ','T')}"></label><br>
        <div class="rs-row"><button class="rs-range rs-action">${t('应用','Apply')}</button><button class="rs-full">${t('重置','Reset')}</button></div>
      </details>`;
      const allowStation=m?.job&&window.Station&&selected[0]?.kind==='node'&&!byObject;
      if(allowStation)html+='<br><br><button class="rs-wide rs-station rs-action">'+t('复核这个节点','Check this node')+'</button>';
      side.innerHTML=html;
      if($('.fg72launch'))$('.fg72launch').onclick=draftSelection;
      if(allowStation)$('.rs-station').onclick=()=>window.Station.open({job:m.job,text:inp},selected[0].id);
      if($('.rs-mode'))$('.rs-mode').onchange=e=>{grouped=e.target.value;render();};
      if($('.rs-add'))$('.rs-add').onclick=()=>{addSeries();render();};
      if($('.rs-range')) {
        $('.rs-range').onclick=()=>{
          const n=sel=>(Date.parse($(sel).value+'Z')-epoch)/(m.step*1000);
          const from=Math.max(0,Math.ceil(n('.rs-from'))),to=Math.min(m.n-1,Math.floor(n('.rs-to')));
          if(!(from<=to))return warn(t('所选范围内没有输出时刻。','No report periods within this range.'));
          first=from;last=to;render();
        };
        $('.rs-full').onclick=()=>{first=0;last=m.n-1;render();};
      }
      side.querySelectorAll('.rs-pick').forEach((el,i)=>{
        const ids=el.querySelector('[data-field=id]');
        if(ids&&fg?.pickObject&&!isolated&&inp){
          const choose=document.createElement('button');
          choose.type='button';choose.className='rs-pick-map7';
          choose.textContent=t('从地图选取','Pick on map');
          ids.closest('label').after(choose);
          choose.onclick=()=>{
            const kind=selected[i].kind;
            fg.pickObject({inp,kind,list:m.ids[kind],current:ids.value,apply:id=>{
              if(!ids.isConnected)return;
              ids.value=id;ids.dispatchEvent(new Event('change',{bubbles:true}));
            }});
          };
        }
        const remove=el.querySelector('.rs-close');
        if(remove)remove.onclick=()=>{
          picks.splice(i,1);
          for(const key of ['line','freq'])if(styles[key]){
            const item=styles[key];item.lines.splice(i,1);item.lines.push(fg.initial(m,key).lines.at(-1));item.tags?.splice(i,1)
          }
          render();
        };
        for(const b of el.querySelectorAll('[data-sort]'))b.onclick=()=>{
          const j=i+(+b.dataset.sort);
          if(j<0||j>=picks.length)return;
          [picks[j],picks[i]]=[picks[i],picks[j]];
          for(const k of ['line','freq'])if(styles[k]){const a=styles[k].lines;[a[j],a[i]]=[a[i],a[j]];const tags=styles[k].tags;if(tags)[tags[i],tags[j]]=[tags[j],tags[i]]}
          render();
        };
        const side7=el.querySelector('.rs-yaxis7');
        if(side7)side7.onchange=()=>{sides.set(picks[i],side7.value);render()};
        el.querySelectorAll('select[data-field]').forEach(s=>s.onchange=()=>{
          if(s.dataset.field==='kind') picks[i]=pick(s.value);
          else if(s.dataset.field==='id')picks[i].id=s.value;
          else picks[i].var=+s.value;
          render();
        });
      });
    }
    const cache=new Map();
    async function values(p) {
      const key=JSON.stringify(p);
      if(!cache.has(key)){
        const a=await api('series',p);
        if(!Array.isArray(a)||a.length!==m.n)throw Error(t('结果数量不符，请重新运行。','Result count changed. Run again.'));
        if(cache.size>=8)cache.delete(cache.keys().next().value);
        cache.set(key,a);
      }
      return cache.get(key).slice(first,last+1);
    }
    function showTable(box,head,rows,onNode=null) {
      const number=(v,k)=>{
        const p=pane==='table'&&k?(grouped==='time'?picks[k-1]:{...picks[0],var:k-1}):null;
        const digits=p&&p.kind!=='sys'&&window.Pro7?.digits?.(p.kind,p.var);
        return Number.isInteger(digits)&&digits>=0&&digits<=12?v.toFixed(digits):fmt(v,7);
      };
      let page=0,col=-1,dir=1;
      const pages=Math.max(1,Math.ceil(rows.length/150));
      const sc=document.createElement('div');sc.className='rs-scr';box.append(sc);
      const footer=document.createElement('div');footer.className='rs-row rs-pages';box.append(footer);
      function draw() {
        sc.innerHTML=`<table><thead><tr>${head.map((h,i)=>`<th title="${t('点击排序','Sort')}">${esc(h)} ${col===i?(dir===1?'↑':'↓'):''}</th>`).join('')}</tr></thead><tbody>${rows.slice(page*150,page*150+150).map(r=>`<tr>${r.map((v,k)=>'<td>'+esc(typeof v==='number'?number(v,k):v??'—')+'</td>').join('')}</tr>`).join('')}</tbody></table>`;
        if(onNode)sc.querySelectorAll('tbody td:first-child').forEach(td=>{
          const id=td.textContent,b=document.createElement('button');b.type='button';b.className='rs-node-check';
          b.textContent=id;b.title=t('复核节点 ','Check node ')+id;b.onclick=()=>onNode(id);td.replaceChildren(b)
        });
        sc.scrollTop=0;
        sc.querySelectorAll('th').forEach((h,i)=>h.onclick=()=>{
          dir=col===i?-dir:1;col=i;
          rows.sort((a,b)=>a[i]==null?(b[i]==null?0:1):b[i]==null?-1:dir*(typeof a[i]==='string'?a[i].localeCompare(b[i],undefined,{numeric:true}):a[i]-b[i]));
          page=0;draw();
        });
        footer.innerHTML=`<span class="rs-note">${rows.length} ${t('行，点表头排序','rows • Sort by clicking a header')}</span><div class="rs-spacer"></div>${pages>1?`<button ${page?'':'disabled'}>${icon('prev')}</button><input type="number" min="1" max="${pages}" value="${page+1}"> / ${pages}<button ${page+1<pages?'':'disabled'}>${icon('next')}</button>`:''}`;
        if(pages>1) {
          footer.querySelector('button').onclick=()=>{page--;draw();};
          footer.querySelector('input').onchange=e=>{page=clamp(Math.floor(+e.target.value)-1,0,pages-1);draw();};
          footer.querySelector('button:last-child').onclick=()=>{page++;draw();};
        }
      }
      draw();
    }

    // Generic chart surface. Coordinates remain model-clock seconds or native units.
    function plot(box,series,{xLabel='',yLabel='',y2='',xFormat=x=>fmt(x),xRange=null,tooltip=null,manual=null,grid=true}={}) {
      const line=document.createElement('div');line.className='rs-row rs-note';
      line.innerHTML=series.map(s=>`<span class="rs-key">${dot(s.color)}${esc(s.name)}</span>`).join('');
      box.append(line);
      const canvas=document.createElement('div');canvas.className='rs-chart';box.append(canvas);
      const action=document.createElement('button');action.innerHTML=icon('save')+'SVG';
      $('.rs-export').prepend(action);
      action.onclick=()=>{
        const svg=canvas.querySelector('svg');if(!svg)return;
        if(svg.fg7)return save('SWMM-'+pane,fg.cloneChart(svg,$('.rs-title').textContent+' · '+$('.rs-title').nextElementSibling.textContent).outerHTML,'svg');
        const clone=svg.cloneNode(true);
        clone.querySelector('.rs-cross')?.remove();
        const h=+clone.getAttribute('height'),w=+clone.getAttribute('width');
        const extra=series.length*20+38;
        clone.setAttribute('viewBox',`0 -${extra} ${w} ${h+extra}`);
        clone.setAttribute('height',h+extra);
        clone.insertAdjacentHTML('afterbegin',`<rect x="0" y="-${extra}" width="${w}" height="${h+extra}" fill="white"/><text x="15" y="-${extra-22}" font-size="14" font-weight="600">${esc($('.rs-title').textContent)} · ${esc($('.rs-title').nextElementSibling.textContent)}</text>`+series.map((s,i)=>`<text fill="${s.color}" x="14" y="-${extra-45-i*20}">● ${esc(s.name)}</text>`).join(''));
        save('SWMM-'+pane,clone.outerHTML,'svg');
      };
      const yBounds=(axis)=>{
        let a=Infinity,b=-Infinity;
        series.filter(s=>!!s.right===axis).forEach(s=>s.data.forEach(([x,y])=>{if(valid(x)&&valid(y)){a=Math.min(a,y);b=Math.max(b,y);}}));
        if(a>b)return [0,1];
        if(a===b) return a===0?[0,1]:[a-Math.abs(a)*.12,b+Math.abs(b)*.12];
        const d=(b-a)*.1;
        return [a>=0&&a<d?0:a-d,b<=0&&b>-d?0:b+d];
      };
      const axis=[yBounds(false),yBounds(true)];
      let [min,max]=xRange||[Infinity,-Infinity];
      if(!xRange)series.forEach(s=>s.data.forEach(([x,y])=>{
        if(valid(x)&&valid(y)){min=Math.min(min,x);max=Math.max(max,x);}
      }));
      if(min>max){min=0;max=1;}
      if(max===min){min-=.5;max+=.5;}
      const bounds=[[min,max],...axis];
      if(fg){
        const value=styles[pane]??=fg.initial(m,pane);
        const tags=series.map(s=>s.name);
        if(value.tags&&pane!=='profile'){
          if(value.tags.some((x,i)=>tags[i]!==x)){
            value.axes.forEach(q=>{q.name='';q.min=q.max=q.step=''});
            value.title='';
          }
          tags.forEach((title,i)=>{if(value.tags[i]!==undefined&&value.tags[i]!==title){value.lines[i].name='';value.lines[i].hide=false}});
        }
        if(pane==='line'&&value.timeSpan!==undefined&&value.timeSpan!==first+'-'+last)
          value.axes[0].min=value.axes[0].max='';
        value.timeSpan=first+'-'+last;
        value.tags=tags;
        value.axes.forEach((a,i)=>{try{fg.scale(a,bounds[i])}catch{a.step=a.min=a.max=''}});
        if(series.every((v,i)=>value.lines[i].hide))value.lines[0].hide=false;
        const edit=document.createElement('button');edit.type='button';edit.className='rs-appearance7';
        edit.textContent=t('图表定制','Options');$('.rs-export').prepend(edit);
        edit.onclick=()=>fg.editor({m,pane,style:styles[pane],series,bounds,change:v=>{
          if(!canvas.isConnected||!canvas.parentElement)return;
          styles[pane]=v;v.timeSpan=first+'-'+last;v.tags=tags;draw();
        }});
        canvas.oncontextmenu=e=>{e.preventDefault();edit.click()};
        redraw=draw;
      }
      function draw() {
        if(fg&&(!canvas.isConnected||canvas.clientWidth===0))return;
        if(fg){
          const style=styles[pane];
          let pie=side.querySelector('.rs-pieset');
          if(pane==='line'&&style.diagram==='pie'){
            if(!pie){
              pie=document.createElement('div');pie.className='rs-pieset';
              pie.innerHTML='<strong>'+t('饼图 · 保存时刻','Pie · saved time')+'</strong><label>'+t('保存点序号','Saved point')+
                 '<input class="rs-pie-index" type="number" min="'+(first+1)+'" max="'+(last+1)+'" step="1"></label>'+
                 '<input aria-label="'+t('选时刻','Saved time')+'" class="rs-pie-range" type="range" min="'+first+'" max="'+last+'"><span class="rs-note"></span>';
              side.prepend(pie);
              const init=canvas.closest('.fp7panel');
              if(!init)pieIndex=clamp(pieIndex,first,last);
              const user=i=>{
                pieIndex=clamp(Number.isInteger(i)?i:first,first,last);draw();
                pie.dispatchEvent(new CustomEvent('pieclock7',{bubbles:true,detail:pieIndex}));
              };
              pie.querySelector('.rs-pie-index').onchange=e=>user(+e.target.value-1);
              pie.querySelector('.rs-pie-range').oninput=e=>user(+e.target.value);
            }
            pie.querySelector('.rs-pie-index').value=pieIndex+1;
            pie.querySelector('.rs-pie-range').value=pieIndex;
            const label=pie.querySelector('span'),text=stamp(pieIndex);
            if(label.textContent!==text)label.textContent=text;
            canvas.pieClock7=i=>{if(i!==pieIndex&&Number.isInteger(i)&&i>=0&&i<m.n){pieIndex=i;draw()}};
          }else{pie?.remove();canvas.pieClock7=null;}
          return fg.render({canvas,line,style,series,pane,bounds,xLabel,yLabel,y2,xFormat,manual,tooltip,redraw:draw,position:pieIndex-first,date:i=>stamp(i+first)});
        }
        const W=Math.max(200,canvas.clientWidth),H=Math.max(160,canvas.clientHeight);
        const L=68,T=26,R=W-(y2?72:38),B=H-43;
        const X=x=>L+(R-L)*(x-min)/(max-min);
        const Y=(v,right=false)=>{
          const [a,b]=axis[+right];
          return B-(v-a)/(b-a)*(B-T);
        };
        const txt=(x,y,label,anchor='middle',color='#637b8c')=>`<text x="${x}" y="${y}" text-anchor="${anchor}" fill="${color}">${esc(label)}</text>`;
        let body=txt(L,T-11,yLabel,'start','#28495e')+(y2?txt(R,T-11,y2,'end',tone[1]):'');
        const nt=clamp(Math.floor((B-T)/52),2,7);
        for(let i=0;i<=nt;i++){
          const y=B-(B-T)*i/nt;
          if(grid||i===0)body+=`<path d="M${L} ${y}H${R}" stroke="#dce6ec" ${i?'stroke-dasharray="4 4"':''}/>`;
          axis.forEach(([a,b],j)=>{if(!j||y2)body+=txt(j?R+8:L-10,y+4,fmt(a+(b-a)*i/nt,4),j?'start':'end',j?tone[1]:'#637b8c');});
        }
        const nx=clamp(Math.floor((R-L)/105),1,9);
        const seen=new Set();
        for(let i=0;i<=nx;i++) {
          const at=min+(max-min)*i/nx, x=pane==='line'?clamp(Math.round(at),0,last-first):at, label=xFormat(x);
          if(!seen.has(label)) body+=txt(X(x),B+17,label,i===nx?'end':i===0?'start':'middle');
          seen.add(label);
        }
        body+=txt((L+R)/2,H-3,xLabel);
        if(manual)body+=manual({X,Y,L,T,R,B,txt});
        else series.forEach((s,j)=>{
          let d='',prev=false;
          const points=s.style==='point';
          const stride=points&&pane==='line'?1:Math.max(1,Math.ceil(s.data.length/(W*3)));
          for(let i=0;i<s.data.length;i+=stride) {
            const indices=[i];
            if(stride>1&&!points){
              let lo=i,hi=i;
              for(let n=i+1;n<Math.min(s.data.length,i+stride);n++){
                if(s.data[n][1]<s.data[lo][1])lo=n;
                if(s.data[n][1]>s.data[hi][1])hi=n;
              }
              indices.push(Math.min(lo,hi),Math.max(lo,hi),Math.min(i+stride-1,s.data.length-1));
            }
            for(const n of indices){
              const [x,y]=s.data[n];
              if(!valid(x)||!valid(y)){prev=false;continue;}
              const u=X(x).toFixed(2),v=Y(y,!!s.right).toFixed(2);
              if(points||s.data.length<35)body+=`<circle cx="${u}" cy="${v}" r="3" fill="${s.color}" opacity="${points ? .67 : 1}" />`;
              if(!points)d+=(prev?'L':'M')+u+' '+v;
              prev=true;
            }
          }
          if(d){
            if(!j&&series.length===1&&s.data.length>1&&!d.slice(1).includes('M'))body+=`<path d="${d}L${X(s.data.at(-1)[0])} ${B}H${X(s.data[0][0])}Z" fill="url(#rs-shade)"/>`;
            body+=`<path d="${d}" stroke="${s.color}" fill="none" stroke-linejoin="round" stroke-width="2.2"/>`;
          }
        });
        canvas.innerHTML=`<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" fill="#1b3448" font-size="11.5" font-family="Segoe UI,Microsoft YaHei UI,sans-serif">
          <defs><linearGradient id="rs-shade" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#0a9083" stop-opacity=".22"/><stop offset="100%" stop-color="#0a9083" stop-opacity=".02"/></linearGradient></defs>
          ${body}<path class="rs-cross" stroke="#6c8999" stroke-dasharray="4 3" fill="none"/></svg><div class="rs-pop" hidden></div>`;
        if(!tooltip)return;
        const pop=canvas.querySelector('.rs-pop'), cross=canvas.querySelector('.rs-cross');
        canvas.onpointerleave=()=>{pop.hidden=true;cross.setAttribute('d','');};
        canvas.onpointermove=e=>{
          const r=canvas.getBoundingClientRect(), mouse=(e.clientX-r.left)/r.width*W;
          const x=clamp((mouse-L)/(R-L),0,1)*(max-min)+min;
          const row=tooltip(x,(e.clientY-r.top)/r.height*H,X,Y);
          if(!row)return;
          const pos=X(row.x);
          cross.setAttribute('d',`M${pos} ${T}V${B}`);
          pop.innerHTML=row.html;pop.hidden=false;
          pop.style.left=clamp(pos+(pos>.5*W?-(pop.offsetWidth+14):14),0,W-pop.offsetWidth)+'px';
          pop.style.top=Math.max(2,Math.min(T+5,H-pop.offsetHeight))+'px';
        };
      }
      let scheduled=false;
      resize=new ResizeObserver(()=>{
        if(scheduled)return;scheduled=true;
        requestAnimationFrame(()=>{scheduled=false;if(canvas.isConnected&&canvas.clientWidth>0)draw()});
      });
      resize.observe(canvas);draw();
    }
    function correspondence(a,b) {
      let n=0,mx=0,my=0,vx=0,vy=0,cov=0,se=0,ae=0;
      a.forEach((x,i)=>{
        const y=b[i];
        if(!valid(x)||!valid(y))return;
        const dx=x-mx,dy=y-my;
        mx+=dx/++n;my+=dy/n;
        vx+=dx*(x-mx);vy+=dy*(y-my);cov+=dx*(y-my);
        se+=(x-y)**2;ae+=Math.abs(x-y);
      });
      return {n,r:vx*vy>0?cov/Math.sqrt(vx*vy):null,rmse:n?Math.sqrt(se/n):null,mae:n?ae/n:null,nse:vy>0?1-se/vy:null};
    }
    function arrangePairTools(){
      const tools=$('.rs-export');
      const plot=$('.rs-pair-sheet'),audit=$('.rs-file-summary');
      if(!tools||!audit)return;
      // Keep the chart, underlying values and audit accessible without sidebar scrolling.
      if(plot){
        plot.classList.remove('rs-wide');
        plot.innerHTML=icon('stats')+t('配对图','Review sheet');
        plot.title=t('查看并导出当前时段的配对图','Review and export the selected window');
        tools.append(plot);
      }
      audit.classList.remove('rs-wide');
      audit.innerHTML=icon('table')+t('配对检查表','Pair audit');
      audit.title=t('导出误差指标、缺测和逐时配对值 CSV','Save statistics, gaps and pairs as CSV');
      tools.insertBefore(audit,plot||null);
      $('.rs-csv')?.classList.remove('rs-action');
    }
    function sampleButton(p,model){
      if(observation?.key===JSON.stringify(p)||p.kind!=='sub'||p.id!=='S1'||p.var!==4||unit(p)!=='L/s'||
        m.n!==47||m.step!==300||m.start!=='2024-07-16T08:05:00'||Math.abs((cache.get(JSON.stringify(p))?.[13]??0)-187.43028259277344)>1.e-5)return;
      const trigger=$('.rs-observe');if(!trigger)return;
      trigger.insertAdjacentHTML('afterend','<button class="rs-experiment rs-wide">'+t('试用合成观测样例','Try synthetic readings')+'</button>');
      $('.rs-experiment').onclick=()=>trigger.readExample();
    }
    async function pairSheet(p,model,samples,field,trigger){
      const request={series:p,step:m.step,start:m.start,total:m.n,unit:unit(p),lang:zh?'zh':'en',
        observed:samples,model,first,last,synthetic:!!field.synthetic,unit_given:!!field.unitGiven};
      const ticket=serial;
      trigger.disabled=true;
      try{
        const preview=await api('observedPreview',request);
        if(ticket!==serial||!dom.parentElement)return;
        const box=document.createElement('dialog');
        box.className='rs-file rs-field-plate';
        box.setAttribute('aria-label',t('配对检查图','Observation review'));
        box.innerHTML='<div class="rs-file-top rs-row"><div class="rs-title">'+t('配对检查图','Observation review')+'　·　'+preview.n+' / '+model.length+'</div><div class="rs-spacer"></div><button class="rs-actual">'+t('放大到原图','Actual size')+'</button><button class="rs-close-sheet">'+t('关闭','Close')+'</button></div>'+
          '<div class="rs-field-paper"><img alt=""></div><div class="rs-file-bottom"><span role="status">'+t('选择文件夹，另建图纸、配对表和复核数据目录。','Choose a folder for a new set of drawings, pairs and data.')+'</span>'+
          '<button class="rs-action rs-save-sheet">'+t('导出 PDF、PSD、SVG 和 PNG','Export PDF, PSD, SVG and PNG')+'</button></div>';
        dom.append(box);
        const find=k=>box.querySelector(k),button=find('.rs-save-sheet'),close=find('.rs-close-sheet'),note=find('[role=status]');
        const fit=find('.rs-actual'),image=find('img'),paper=find('.rs-field-paper');
        let busy=false;
        const dismiss=()=>{if(!busy){box.close();box.remove();trigger.focus()}};
        box.oncancel=e=>{e.preventDefault();dismiss()};
        box.onclose=()=>box.remove();close.onclick=dismiss;
        fit.onclick=()=>{
          const full=paper.classList.toggle('is-full');
          fit.textContent=full?t('适应窗口','Fit'):t('放大到原图','Actual size');
          paper.scrollTo(0,0);
        };
        button.onclick=async()=>{
          if(busy)return;
          busy=button.disabled=close.disabled=true;
          note.textContent=t('正在准备图纸…','Preparing sheets…');
          try{
            const folder=await api('observedExport',{...request,sha:preview.sha});
            note.textContent=folder?t('已保存到 ','Saved in ')+folder:t('已取消，没有导出。','Cancelled. No files written.');
          }catch(err){note.textContent=String(err.message||err);}
          finally{busy=button.disabled=close.disabled=false;}
        };
        image.alt=desc(p);image.src=preview.src;box.showModal();
      }catch(e){warn(e);}finally{trigger.disabled=false;}
    }
    let observation=null;
    const dismissed=new Set();
    function fileStatus(field,p,save){
      const {stats:s,error,examples={},line}=field;
      const total=m.n;
      const labels={
        missing:t('缺测','Missing'),invalid:t('格式无效','Invalid'),
        outside:t('保存时段外','Outside timespan'),offGrid:t('不在保存时刻','Off grid'),
        duplicates:t('同值重复','Duplicates'),conflicts:t('同刻冲突','Conflicts')
      };
      const notices={
        empty:t('文件为空，未读取到观测记录。','No observations in this file.'),
        grid:t('模型的时钟或保存步长无效。','Invalid model clock or reporting interval.'),
        size:t('请将文件拆分到 16 MiB 和 50 万条记录以内。','Split into files below 16 MiB and 500,000 rows.'),
        width:t('单行列数过多或单元格过长。','Too many columns or an oversized cell.'),
        separator:t('请统一使用逗号、分号或制表符分列。','Use a single delimiter such as a comma, semicolon or tab.'),
        quotes:t('引号不成对，或引号后混有其他内容。','Check unmatched quotes and stray text after quoted cells.'),
        header:t('首列请写“时间”或 Time。先将时区统一到模型时钟，再去掉时区标记。','Use Time in the first header. Align the time zone to the model clock before removing zone labels.'),
        columns:t('无法确定观测列。保留“时间,实测”两列，或在多列中只标记一个“实测”列。','Keep Time and Observed, or label exactly one Observed column. Check row lengths.'),
        unit:t('观测单位与首条序列不符或有歧义。请先换算并检查表头。','The observation unit differs or is unclear. Check the header and convert first.'),
        identity:t('来源对象或变量与当前首条模拟序列不符，或来源标记不完整。请选择导出时的对象与变量。','Different or incomplete source identity. Select the original model object and variable.'),
        origin:t('观测标题与教学标记不一致。请核对导出的原始表头。','Observation label and synthetic marker disagree. Check the original exported header.'),
        model:t('识别到模拟结果列，请换用实测资料。','This looks like a simulation column. Select measurements.'),
        encoding:t('文件含控制字符或乱码。请检查文本编码并另存为 UTF-8 CSV。','Control characters or encoding errors. Check the source and save as UTF-8 CSV.'),
        decimal:t('数字中有逗号。请使用小数点并去掉千位分隔。','Use a decimal point and remove thousands separators.'),
        conflicts:t('同一保存时刻有不同数值。请核查记录，保留一个可信值。','Different readings share a timestamp. Check the source and keep one verified value.'),
        noMatch:t('没有可配对的记录。请核对日期、时区、保存起点和步长。','No matching samples. Check the date, time zone, first saved time and interval.')
      };
      const box=document.createElement('dialog');
      box.className='rs-file';
      box.setAttribute('aria-label',t('观测记录检查','Review observations'));
      dom.append(box);
      let strip='',detail='';
      if(!error){
        const bins=Math.min(total,92),filled=new Uint32Array(bins);
        for(const ms of field.column.keys())filled[Math.floor((ms-epoch)/(m.step*1000)*bins/total)]++;
        for(let k=0;k<bins;k++){
          const n=Math.ceil((k+1)*total/bins)-Math.ceil(k*total/bins);
          strip+='<i data-rs="'+(filled[k]===n?'full':filled[k]?'some':'none')+'"></i>';
        }
        const from=field.header?' · '+esc(field.source):'';
        const keyNote=!Number.isInteger(field.index)?t('仅核对登记读数。未包含文件导入时剔除的原始记录。','Registered values only. Import exclusions are unavailable.'):field.binding?t('来源对象和变量标识已匹配，仍需核实所属工程。','Source object and variable match. Verify the project separately.'):
          field.legacy?t('已核对旧表首列的对象与变量。请另核实所属工程。','Original column name matches. Verify the project separately.'):
          t('此文件缺少可核验的对象和变量标识。请人工确认测点归属。','No verified source identity. Confirm the station and variable manually.');
        detail='<div class="rs-file-lead">'+t('匹配 ','Matched ')+s.matched+' / '+total+t(' 个保存时刻',' saved times')+'　'+fmt(100*s.matched/total,4)+'%</div>'+
          '<div>'+(Number.isInteger(field.index)?t('读取第 ','Use column ')+(field.index+1)+t(' 列','')+from:t('登记值','Registered'))+'　·　'+t('数据行 ','Rows ')+s.rows+'</div>'+
          '<div class="rs-note">'+keyNote+'</div>'+
          '<div class="rs-file-strip" aria-hidden="true">'+strip+'</div><div class="rs-file-span"><span>'+stamp(0)+'</span><span>'+stamp(total-1)+'</span></div>'+
          '<div class="rs-note">'+t('深绿全匹配，浅绿部分匹配，灰色无配对。按整个保存时段统计。','Dark green covers all times, light green some, grey none. Full saved period.')+'</div>';
      }else{
        const where=examples.conflicts?.[0]??(error==='noMatch'?null:line);
        detail='<div class="rs-file-alert" role="alert">'+(where?t('第 '+where+' 行　','Row '+where+' · '):'')+esc(notices[error]||t('文件格式无效。','Invalid format.'))+'</div>';
      }
      const pairs=Object.entries(labels).map(([key,text])=>{
        const at=examples[key]?.join(', ');
        return '<div class="rs-file-pair"><div>'+text+(at?'<div class="rs-note">'+t('示例行 ','Rows ')+at+'</div>':'')+'</div><b>'+s[key]+'</b></div>';
      }).join('');
      const note=error?t('请核对原始记录，当前图表未变动。','Review the source. The chart is unchanged.'):
        field.binding?.manual?t('原始观测未注明单位。请再次确认使用 ','No unit in the original file. Reconfirm ')+esc(unit(p))+t('。','.') :
        field.unitGiven?t('表头单位已匹配。请确认测点与模型对象、水位基准、时间口径一致。','Units match. Check the station, vertical datum and model clock.'):
        t('表头未注明单位。继续即按 ','No unit in the header. Continue only if readings are in ')+esc(unit(p))+t(' 使用。请核对测点、时钟和水位基准。','. Check the station, clock and vertical datum.');
      box.innerHTML='<div class="rs-file-top"><h2>'+t('核对观测记录','Review observations')+'</h2><div>'+esc(desc(p))+'　·　'+t('每次保存间隔 ','Report every ')+m.step+' s</div></div>'+
        '<div class="rs-file-body">'+(field.synthetic?'<div class="rs-file-alert">'+t('教学用合成读数，不代表现场监测。','Synthetic teaching readings. No field measurements.')+'</div>':'')+detail+(s.rows?'<div class="rs-file-cols">'+pairs+'</div>':'')+
        '<div class="'+(error||field.unitGiven?'rs-file-step':'rs-file-alert')+'">'+note+'</div>'+
        '<div class="rs-file-step rs-note">'+(error?esc(t('格式示例　','Example　')+stamp(0)+',12.3'):t('仅用同刻有效值，缺测不插值，−9999 视为缺测。指标只覆盖图表当前选定的时段。','Exact pairs only. Missing values including −9999 are never filled. Metrics use the selected window.'))+'</div></div>'+
        '<div class="rs-file-bottom"><button autofocus class="rs-file-cancel">'+(error||!save?t('知道了','Close'):t('取消','Cancel'))+'</button>'+
        (error||!save?'':'<button class="rs-file-apply rs-action">'+(field.unitGiven?t('添加观测','Add observations'):t('确认单位并添加','Confirm units and add'))+'</button>')+'</div>';
      const dismiss=()=>{box.close();box.remove()};
      box.onclose=()=>box.remove();
      box.oncancel=e=>{e.preventDefault();dismiss()};
      box.querySelector('.rs-file-cancel').onclick=dismiss;
      if(!error&&save)box.querySelector('.rs-file-apply').onclick=()=>{dismiss();save();};
      box.showModal();
    }
    function compareButton(p) {
      const key=JSON.stringify(p);
      if(observation?.auto&&(key!==observation.key||picks.length>1))observation=null;
      if(!isolated&&pane==='line'&&picks.length===1&&!dismissed.has(key)&&!observation){
        const field=window.Flow7Analytics?.lookup(m,p);
        if(field?.column.size){
          const column=new Map();for(const [ms,y] of field.column)column.set((ms-epoch)/(m.step*1000),y);
          observation={key,column,field,auto:true};
        }
      }
      const current=observation?.key===key;
      const instruction=t('时间与实测值两列。单位请用 ','Use time and value in ')+esc(unit(p))+t('，示例如下。','. Example');
      side.insertAdjacentHTML('beforeend','<button class="rs-observe rs-wide">'+(current?t('移除实测数据','Remove observations'):t('对照实测 CSV','Compare observed CSV'))+'</button>'+
        (current?'<div class="rs-match"></div>':'<p class="rs-note">'+instruction+'<br>'+stamp(first)+',12.3</p>'));
      const ticket=serial;
      const button=$('.rs-observe');
      button.onclick=()=>read(false);button.readExample=()=>read(true);
      if(!isolated&&window.Flow7Analytics){
        const linked=window.Flow7Analytics.lookup(m,p);
        if(current&&observation.field!==linked){
          button.insertAdjacentHTML('afterend','<button class="rs-register7 rs-wide">'+t('在校准中登记此列','Register for calibration')+'</button>');
          $('.rs-register7').onclick=()=>{
            window.Flow7Analytics.register(m,p,observation.field);
            observation.field=window.Flow7Analytics.lookup(m,p);
            render();
          };
        }else if(!current&&linked){
          button.insertAdjacentHTML('afterend','<button class="rs-recall7 rs-wide">'+t('载入已登记读数','Use registered readings')+'</button>');
          $('.rs-recall7').onclick=()=>{
            const column=new Map();for(const [ms,y] of linked.column)column.set((ms-epoch)/(m.step*1000),y);
            observation={key,column,field:linked};render();
          };
        }
      }
      async function read(lesson){
        if(current){dismissed.add(key);observation=null;render();return;}
        try{
          const raw=await api(lesson?'observedExample':'readObserved',{});
          if(raw==null||ticket!==serial||!dom.parentElement)return;
          const field=FieldCSV.parse(raw,{unit:unit(p),first:epoch,count:m.n,step:m.step,target:targetSeries(p)});
          fileStatus(field,p,()=>{
            if(ticket!==serial||!dom.parentElement)return;
            const column=new Map();
            for(const [ms,y]of field.column)column.set((ms-epoch)/(m.step*1000),y);
            observation={key,column,field};render();
          });
        }catch(e){warn(e);}
      };
    }
    function matchNotes(p,c,model,samples){
      const target=$('.rs-match');if(!target)return;
      const u=esc(unit(p)),v=x=>valid(x)?(x>0?'+':'')+fmt(x):'—';
      let note='';
      if(!c.n)note=t('本时段没有配对。请扩展起止时间。','No pairs in this window. Extend the time range.');
      else if(!c.peakCovered)note=t('模拟最大值时刻缺测。以下峰差只比较有配对的点。','No observation at the model maximum. Peak errors use matched samples.');
      else if(c.n!==c.span)note=t('时段有缺口，无法确认实测峰是否完整。','Gaps may hide the measured peak.');
      else if(c.n<2)note=t('单点无法判断趋势。','One point cannot establish a trend.');
      const field=observation.field;
      const lag=c.lag===null||!c.peakCovered?'—':v(c.lag/60)+' min';
      const lagNote=!c.peakCovered?t('模拟最大值未配对，时差留空。','Lag omitted when the model maximum is unpaired.'):c.lag===null?t('单个样本或并列最高值，时差留空。','Peak lag omitted for a single point or tied maxima.'):t('正值表示模拟偏晚。','Positive lag means the model peaks later.');
      target.innerHTML='<div class="rs-match-title">'+t('当前时段','This window')+' · '+c.n+' / '+c.span+'</div>'+
        (field.synthetic?'<div class="rs-alert62">'+t('合成教学数据','Synthetic teaching data')+'</div>':'')+
        (note?'<div class="rs-alert62">'+note+'</div>':'')+
        (c.n?'<p>'+t('模拟减实测','Model minus observed')+'<br>'+t('平均偏差　','Mean bias　')+'<b>'+v(c.bias)+' '+u+'</b><br>'+t('配对峰差　','Paired peak Δ　')+'<b>'+v(c.peakDiff)+' '+u+'</b><br>'+t('峰现时差　','Peak lag　')+'<b>'+lag+'</b></p>':'')+
        '<details><summary>'+t('如何读数','Interpretation')+'</summary><p>'+lagNote+'</p><p>'+t('只比同刻配对。NSE 为 1 表示逐点一致，小于 0 表示误差平方和高于使用实测均值。实测不变时无法计算。','Exact pairs only. NSE at 1 indicates agreement. Below 0 the observed mean has a smaller sum of squared errors. Undefined for constant observations.')+'</p>'+
        '<p>'+t('请留出未参与调参的独立降雨事件作验证。','Validate using separate events held out from fitting.')+'</p></details>'+
        (c.n?'<button class="rs-pair-sheet rs-action rs-wide">'+t('生成配对图','Create review sheet')+'</button>':'')+
        '<button class="rs-file-again rs-wide">'+t('复查观测来源','Review source')+'</button>'+
        '<button class="rs-file-summary rs-wide">'+t('导出配对检查表','Export pair audit')+'</button>';
      const plot=target.querySelector('.rs-pair-sheet');
      if(plot)plot.onclick=()=>pairSheet(p,model,samples,field,plot);
      target.querySelector('.rs-file-summary').onclick=()=>{
        const keys=t('范围|项目|数值|单位或说明','Scope|Item|Value|Unit or note').split('|');
        const tag=t('全文件','Full file'),here=t('当前时段','Selection');
        const table=[keys,
          [tag,t('首条模拟序列','First model series'),title(p),unit(p)],
          [tag,t('观测列号','Observation column'),(field.index??0)+1,field.source||t('登记值','Registered')],
          [tag,t('实测单位','Observation unit'),field.unitGiven||unit(p),field.unitGiven?t('表头','Header'):t('手动确认','Confirmed')],
          [tag,t('首次保存','First report'),stamp(0),t('模型时钟','Model clock')],
          [tag,t('保存间隔','Report interval'),m.step,'s'],
          [tag,t('输入记录','Input rows'),field.stats.rows,''],
          [tag,t('可用记录','Matched'),field.stats.matched,'']];
        for(const [key,zh,en] of [['missing','缺测','Missing'],['invalid','格式无效','Invalid'],['outside','保存时段外','Outside timespan'],['offGrid','不在保存时刻','Off grid'],['duplicates','同值重复','Duplicates']]){
          table.push([tag,t(zh,en),field.stats[key],field.examples?.[key]?.length?t('示例行 ','Rows ')+field.examples[key].join(', '):'']);
        }
        table.push([here,t('开始','Start'),stamp(first),''],[here,t('结束','End'),stamp(last),''],
          [here,t('配对时刻','Paired'),c.n,t('保存时刻数 ','Saved times ')+c.span],
          [here,t('最长连续未配对','Longest gap'),c.longest,t('保存时刻数','Saved times')],
          [here,'RMSE',c.rmse,unit(p)],[here,'MAE',c.mae,unit(p)],[here,'NSE',c.nse,''],[here,'Pearson r',c.r,''],
          [here,t('平均偏差','Mean bias'),c.bias,unit(p)],
          [here,t('配对模拟最大值','Paired model maximum'),c.xPeak,unit(p)],
          [here,t('配对实测最大值','Paired observation maximum'),c.yPeak,unit(p)],
          [here,t('配对峰差','Paired peak difference'),c.peakDiff,unit(p)],
          [here,t('配对峰现时差','Paired peak lag'),c.peakCovered?c.lag:null,'s'],
          [here,t('偏差与时间差','Difference convention'),t('模拟减实测','Model minus observed'),t('空值表示不可用','Blank when undefined')],
          [here,t('备注','Notes'),note,lagNote],
          ['', '', '', ''],
          [t('模型时刻','Model time'),t('模拟值','Simulated'),obsHeading(p,field),t('模拟减实测','Model minus observed')]);
        for(let i=0;i<model.length;i++){
          const x=model[i],y=samples[i];
          table.push([stamp(first+i),x,y,valid(x)&&valid(y)?x-y:null]);
        }
        save('SWMM-Paired',table.map(row=>row.map(cell).join(',')).join('\r\n'));
      };
      target.querySelector('.rs-file-again').onclick=()=>fileStatus(field,p,null);
    }
    function analyze(p,a) {
      const ob=observation?.key===JSON.stringify(p[0])&&['line','table'].includes(pane)?a[0].map((_,i)=>observation.column.get(i+first)??null):null;
      const names=p.map(desc),namesOnly=p.map(title),units=p.map(unit);
      const columns=a.slice();
      if(ob){names.push(obsLabel(p[0],observation.field));units.push(units[0]);columns.push(ob);}
      if(!ob&&['line','table'].includes(pane))sampleButton(p[0],a[0]);
      if(ob)matchNotes(p[0],FieldCSV.compare(a[0],ob,m.step),a[0],ob);
      const header=[t('时刻','Time'),...names];
      const exportHeader=ob?[...header.slice(0,-1),obsHeading(p[0],observation.field)]:header;
      const rows=()=>a[0].map((_,i)=>[stamp(first+i),...columns.map(v=>v[i])]);
      const range=stamp(first)+'  –  '+stamp(last)+'   ·   '+(last-first+1)+t(' 个时刻',' samples');
      if(pane==='table'){
        const r=rows(), box=controls(t('时间序列表','Time series table'),range,()=>[exportHeader,...r]);
        showTable(box,header,r);return;
      }
      if(pane==='event'){
        const h=[t('开始','Start'),t('结束','End'),t('历时 (h)','Duration (h)'),t('超标时长 (h)','Above (h)'),t('峰值','Peak'),t('峰值时刻','Peak time'),t('超标均值','Mean above threshold')];
        const events=[];
        let current=null;
        a[0].forEach((v,i)=>{
          if(!valid(v)||v<=threshold)return;
          if(!current||(i-current.end-1)*m.step>gap*60) {
            current={start:i,end:i,peak:v,at:i,sum:0,n:0};events.push(current);
          }
          current.end=i;current.sum+=v;current.n++;
          if(v>current.peak){current.peak=v;current.at=i;}
        });
        const r=events.map(x=>[stamp(first+x.start),stamp(first+x.end),(x.end-x.start+1)*m.step/3600,x.n*m.step/3600,x.peak,stamp(first+x.at),x.sum/x.n]);
        const box=controls(names[0],range,()=>[h,...r]);
        box.innerHTML=`<div class="rs-row"><label class="rs-extra">${t('大于阈值','Above threshold')}<input type="number" step="any" value="${threshold}" class="rs-limit">${esc(units[0])}</label>
        <label class="rs-extra">${t('合并间隔 ≤','Merge gap ≤')}<input type="number" min="0" step="any" value="${gap}" class="rs-gap">min</label><button class="rs-recalc rs-action">${t('更新','Update')}</button></div><div class="rs-note">${t('每个超标样本按一个报告步长计。事件历时含合并间隔，超标时长和均值不含间隔。','Each above-threshold sample counts for one report interval. Only the duration includes merged gaps.')}</div>`;
        $('.rs-recalc').onclick=()=>{threshold=+$('.rs-limit').value;gap=Math.max(0,+$('.rs-gap').value);render();};
        showTable(box,h,r);return;
      }
      if(pane==='scatter'){
        const stats=correspondence(a[0],a[1]);
        const box=controls(t('同步时刻散点','Paired observations'),range,()=>[header,...rows()]);
        showCards([[t('有效点对','Valid pairs'),stats.n],[t('皮尔逊相关系数','Pearson r'),fmt(stats.r)],['R²',stats.r==null?'—':fmt(stats.r**2)]]);
        const data=a[0].map((x,i)=>[x,a[1][i],i]).filter(([x,y])=>valid(x)&&valid(y));
        plot(box,[{name:names[0]+' × '+names[1],data,style:'point',color:tone[0]}],{xLabel:names[0],yLabel:names[1],tooltip:(x,y,X,Y)=>{
          let dist=Infinity,best;
          data.forEach(d=>{const gap=(X(x)-X(d[0]))**2+(y-Y(d[1]))**2;if(gap<dist){best=d;dist=gap;}});
          if(best)return {x:best[0],html:stamp(first+best[2])+'<div>X · '+fmt(best[0])+' &nbsp; Y · '+fmt(best[1])+'</div>'};
        }});return;
      }
      const stats=a.map(summary),s=stats[0];
      if(pane==='stats'){
        const h=[t('序列','Series'),t('有效数','Valid'),t('最小值','Min'),t('均值','Mean'),t('最大值','Max'),t('峰值时刻','Peak time'),t('标准差','Std dev'),'P10','P50','P90','P95','P99'];
        const r=stats.map((v,i)=>[names[i],v.n,v.lo,v.avg,v.hi,v.n?stamp(first+v.peak):'—',v.sd,...[.1,.5,.9,.95,.99].map(v.q)]);
        const box=controls(t('描述统计','Descriptive statistics'),range,()=>[h,...r]);
        showTable(box,h,r);
        box.insertAdjacentHTML('beforeend',`<div class="rs-note">${t('按输出时刻等权统计，采用总体标准差，分位数线性内插。报告步长之间的极值请查阅运行报告。','Equal weight per period, population standard deviation and linearly interpolated percentiles. See the report for between-period extremes.')}</div>`);
        return;
      }
      const freq=pane==='freq', axes=[...new Set(units)];
      if(axes.length>2){
        controls(t('比较序列','Compare series'),range).innerHTML=`<div class="rs-msg">${t('图表最多支持两种不同单位。请更换变量，或在数据表中查看。','Choose up to two units for a chart, or compare these values in the table.')}</div>`;return;
      }
      const assignment=p.map(q=>sides.get(q)||'');
      if(ob)assignment.push(assignment[0]);
      const locked=[];
      let conflict=false;
      const fix=(i,j)=>{if(locked[j]!==undefined&&locked[j]!==units[i])conflict=true;locked[j]=units[i];return j;};
      assignment.forEach((side,i)=>{if(side)fix(i,side==='right'?1:0)});
      const axisList=assignment.map((side,i)=>side?+(side==='right'):locked.indexOf(units[i])>=0?locked.indexOf(units[i]):fix(i,locked[0]===undefined?0:1));
      if(conflict){
        controls(t('纵轴单位冲突','Axis unit conflict'),range).innerHTML='<div class="rs-msg">'+t('同一侧纵轴只能显示一种单位。请换到另一侧，或选择自动轴。','One unit per Y axis. Choose the other side or automatic axes.')+'</div>';return;
      }
      axes[0]=locked[0]??'';axes[1]=locked[1]===undefined?'':locked[1]||t('无量纲','Unitless');
      const series=columns.map((v,i)=>{
        const data=freq?stats[i].samples.slice().reverse().map((y,k)=>[100*(k+1)/(stats[i].n+1),y]):v.map((y,k)=>[k,y]);
        return {name:names[i],unit:units[i],kind:p[i]?.kind,variable:p[i]?.var,id:p[i]?.id,color:tone[i]||'#c43b69',right:!!axisList[i],data,style:i===a.length?'point':'line'};
      });
      const box=controls(namesOnly[0],range,freq?()=>[[t('序列','Series'),t('超越频率 (%)','Exceedance (%)'),t('数值','Value')],...series.flatMap(s=>s.data.map(d=>[s.name,...d]))]:()=>{
        const derived=styles.line;
        if(fg&&derived&&derived.diagram!=='line')return fg.compositionRows(series,derived,pieIndex-first,i=>stamp(i+first));
        return [exportHeader,...rows()];
      });
      if(ob) {
        const c=correspondence(a[0],ob);
        showCards([[t('实测匹配','Matched samples'),c.n],['RMSE',fmt(c.rmse)],['MAE',fmt(c.mae)],['NSE',fmt(c.nse)],[t('相关系数','Pearson r'),fmt(c.r)]]);
      } else if(freq){
        showCards([['P10',fmt(s.q(.1))],['P50',fmt(s.q(.5))],['P90',fmt(s.q(.9))],['P95',fmt(s.q(.95))]]);
      } else {
        showCards([[t('峰值','Peak')+' · '+units[0],fmt(s.hi)],[t('峰值时刻','Peak time'),s.n?short(first+s.peak):'—'],[t('平均值','Mean'),fmt(s.avg)],[t('最小值','Minimum'),fmt(s.lo)]]);
      }
      const locate=(x,s)=>clamp(freq?Math.round(x*(s.data.length+1)/100)-1:Math.round(x),0,Math.max(0,s.data.length-1));
      plot(box,series,{
        xLabel:freq?t('经验超越频率 (%)','Empirical exceedance (%)'):t('模型时间','Model time'),yLabel:axes[0],y2:axes[1],xRange:freq?[0,100]:[0,last-first],
        xFormat:(x,mode='auto')=>{
          if(freq)return fmt(x);
          const i=first+clamp(Math.round(x),0,last-first);
          if(mode==='step')return String(i+1);
          if(mode==='dateTime')return stamp(i).slice(5);
          if(mode==='time')return stamp(i).slice(11);
          if(mode==='date')return stamp(i).slice(0,10);
          return short(i);
        },
        tooltip:x=>{
          const n=locate(x,series[0]);
          return {x:freq?x:n,html:(freq?fmt(x,3)+' %':stamp(first+n))+series.map((s,i)=>styles[pane]?.lines?.[i]?.hide?'':`<div>${dot(styles[pane]?.lines?.[i]?.color||s.color)}${esc(s.name)} · ${fmt(s.data[locate(x,s)]?.[1],7)}</div>`).join('')};
        }
      });
      if(freq)box.insertAdjacentHTML('beforeend',`<div class="rs-note">${t('横轴采用降序秩次 / (有效数 + 1)。上方分位数按非超越概率计算。','Exceedance uses descending rank / (n + 1). Percentiles above are non-exceedance quantiles.')}</div>`);
      else box.insertAdjacentHTML('beforeend',`<div class="rs-note">${t('指标取首条序列的报告时刻样本。需要内部计算步的峰值时，请查阅运行报告。','Summary uses saved samples of the first series. See the report for internal-step extremes.')}</div>`);
    }

    function timeControl() {
      side.insertAdjacentHTML('beforeend',`<div class="rs-pick"><strong>${t('报告时刻','Report time')}</strong>
        <div class="rs-row"><input type="range" style="width:100%" min="0" max="${m.n-1}" step="1" value="${index}" class="rs-clock"></div>
        <div class="rs-row"><button class="rs-before" title="${t('上一个','Previous')}" ${index?'':'disabled'}>${icon('prev')}</button><span class="rs-note" style="flex:1;text-align:center">${stamp(index).replace(' ','<br>')}</span>
        <button class="rs-after" title="${t('下一个','Next')}" ${index<m.n-1?'':'disabled'}>${icon('next')}</button></div></div>`);
      $('.rs-clock').onchange=e=>{index=+e.target.value;render();};
      $('.rs-clock').oninput=e=>$('.rs-clock').closest('.rs-pick').querySelector('.rs-note').innerHTML=stamp(+e.target.value).replace(' ','<br>');
      $('.rs-before').onclick=()=>{index--;render();};
      $('.rs-after').onclick=()=>{index++;render();};
    }
    async function snapshot(p,n) {
      timeControl();
      const values=await api('slice',{kind:p.kind,var:p.var,index});
      if(serial!==n)return;
      const h=[t('对象','Object'),...m.vars[p.kind].map(v=>v[zh?'zh':'en']+' ('+v.unit+')')];
      if(grouped==='bars'){
        const ranking=m.ids[p.kind].map(id=>[id,values[id]]).filter(row=>valid(row[1])).sort((a,b)=>b[1]-a[1]);
        const label=h[p.var+1];
        const box=controls(kinds[p.kind]+' · '+label,stamp(index)+'   ·   '+ranking.length+t(' 个对象',' objects'),()=>[[h[0],label],...ranking]);
        const cut=ranking.slice(0,24);
        if(!cut.length){box.textContent=t('没有可用的数值。','No valid values.');return;}
        const first=cut[0],last=cut.at(-1);
        const from=Math.min(0,last[1]),to=Math.max(0,first[1]);
        const position=x=>100*(x-from)/(to-from||1);
        box.innerHTML=`<div class="rs-note">${t('按原值降序显示前 24 项。CSV 包含所有有效对象。','Top 24 by value. CSV includes all valid objects.')}</div>
          <div class="rs-scr">${cut.map(([id,v],i)=>`<div class="rs-bar"><span>${i+1}</span><strong>${esc(id)}</strong><div><i style="left:${position(Math.min(0,v))}%;width:${Math.abs(position(v)-position(0))}%;background:${v<0?tone[1]:tone[0]}"></i><b style="left:${position(0)}%"></b></div><span>${fmt(v,6)}</span></div>`).join('')}</div>`;
        return;
      }
      const all=await Promise.all(m.vars[p.kind].map((_,v)=>p.var===v?values:api('slice',{kind:p.kind,var:v,index})));
      if(serial!==n)return;
      const rows=m.ids[p.kind].map(id=>[id,...all.map(d=>d[id])]);
      rows.sort((a,b)=>b[1+p.var]-a[1+p.var]);
      showTable(controls(kinds[p.kind]+' · '+stamp(index),t('初始按选定变量降序排列','Sorted by selected variable')+' · '+h[p.var+1],()=>[h,...rows]),h,rows);
    }
    async function profile(n) {
      if(!profileGraph)profileGraph=graph(inp,m);
      const {starts,paths}=profileGraph;
      side.innerHTML='';
      if(!starts.length) {
        controls(tabs.profile).innerHTML=`<div class="rs-msg">${t('需要至少一条在 INP 中定义、且两端节点和管段均有输出的管道。','A conduit in the INP with results for both endpoints and the conduit is required.')}</div>`;return;
      }
      if(!station) station=starts.includes(focus?.id)?focus.id:starts[0];
      const map=paths(station);
      if(!map.to.includes(end))end=map.to.at(-1);
      const manual=customPipes!==null;
      const pipes=manual?customPipes:map.path(end);
      if(manual&&pipes.length)end=pipes.at(-1).to.id;
      side.innerHTML=`<div class="rs-pick"><strong>${t('剖面路径','Profile route')}</strong>
        <label>${t('上游节点','Upstream node')}<select class="rs-start">${starts.map(id=>opt(id,id,id===station)).join('')}</select></label>
        <label>${t('下游节点','Downstream node')}<select class="rs-end">${map.to.map(id=>opt(id,id,id===end)).join('')}</select></label>
        <button class="rs-manual7" aria-pressed="${manual}">${manual?t('恢复自动寻路','Use shortest path'):t('手动逐段选择','Pick conduits manually')}</button>
        <div class="rs-custom7"></div></div>`;
      $('.rs-start').onchange=e=>{station=e.target.value;end='';customPipes=null;render()};
      $('.rs-end').onchange=e=>{end=e.target.value;customPipes=null;render()};
      const manualButton=$('.rs-manual7');
      if(fg?.pickRoute){
        const choose=document.createElement('button');
        choose.type='button';choose.className='rs-pick-map7';
        choose.textContent=t('在地图选取两点','Pick two on map');
        manualButton.before(choose);
        choose.onclick=()=>fg.pickRoute({inp,network:profileGraph,from:station,to:end,apply:(a,b)=>{
          if(!choose.isConnected||pane!=='profile')return;
          dom.dispatchEvent(new Event('routechanged7',{bubbles:true}));
          station=a;end=b;customPipes=null;render();
        }});
      }
      manualButton.dataset.path=JSON.stringify(manual?pipes.map(p=>p.id):null)
      manualButton.onclick=()=>{customPipes=manual?null:[];render()};
      const optionsFor=selected=>{
        let visited=new Set([station,...selected.map(x=>x.to.id)])
        let last=selected.at(-1)?.to||profileGraph.node.get(station.toUpperCase())
        return last.edges.filter(e=>!visited.has(e.to.id))
      }
      manualButton.restorePipes=ids=>{
        const tmp=[]
        for(const id of ids){
          const pipe=optionsFor(tmp).find(p=>p.id===id)
          if(!pipe)return false
          tmp.push(pipe)
        }
        customPipes=tmp;render();return true
      }
      if(manual){
        const options=optionsFor(pipes)
        $('.rs-end').disabled=true;
        $('.rs-custom7').innerHTML=`<label>${t('下一条出流管段','Next outgoing conduit')}<select class="rs-segment7">${options.map((e,i)=>opt(i,e.id+' → '+e.to.id,!i)).join('')}</select></label>
        <div class="rs-row"><button class="rs-append7" ${options.length?'':'disabled'}>${t('接入','Append')}</button><button class="rs-pop7" ${pipes.length?'':'disabled'}>${t('移除末段','Back')}</button></div>
        <p class="rs-note">${t('只列出当前剖面可用、不会重复经过同一节点的顺向管段。','Only available downstream conduits without repeated nodes.')}</p>`
        $('.rs-append7').onclick=()=>{const next=options[+$('.rs-segment7').value];if(next){customPipes=[...pipes,next];render()}}
        $('.rs-pop7').onclick=()=>{customPipes=pipes.slice(0,-1);render()}
        const box7=$('.rs-custom7');
        box7.insertAdjacentHTML('beforeend','<details><summary>'+t('按管号编辑顺序','Edit conduit order')+'</summary>'+
          '<p>'+t('每行一条管号，按上游至下游顺序。粘贴、调序或改写后点应用。','One ID per line in downstream order. Paste or reorder and apply.')+'</p>'+
          '<textarea class="rs-draft7" spellcheck="false">'+esc(pipes.map(p=>p.id).join('\n'))+'</textarea>'+
          '<button class="rs-commit7">'+t('应用序列','Apply IDs')+'</button><div role="status"></div></details>');
        const draft=$('.rs-draft7');
        draft.insertAdjacentHTML('beforebegin','<div class="rs-row">'+
          [['add',t('插入','Insert')],['remove',t('移除','Remove')],['up','↑'],['down','↓'],['clear',t('清空','Clear')]].map(([id,txt])=>'<button data-shift7="'+id+'">'+txt+'</button>').join('')+'</div>');
        const allLinks=[...profileGraph.node.values()].flatMap(n=>n.edges.map(e=>e.id));
        draft.insertAdjacentHTML('beforebegin','<select class="rs-insert7">'+allLinks.map(x=>opt(x,x,x===options[0]?.id)).join('')+'</select>');
        for(const b of box7.querySelectorAll('[data-shift7]'))b.onclick=()=>{
          const items=draft.value?draft.value.split('\n'):[];
          let i=draft.value.slice(0,draft.selectionStart).split('\n').length-1;
          const act=b.dataset.shift7;
          if(act==='add'){if(items.length&&draft.selectionStart===draft.value.length)i++;items.splice(i,0,$('.rs-insert7').value);}
          else if(act==='clear')items.length=0;
          else if(act==='remove')items.splice(i,1);
          else{
            const j=i+(act==='down'?1:-1);if(j<0||j>=items.length)return;
            [items[i],items[j]]=[items[j],items[i]];i=j;
          }
          draft.value=items.join('\n');
          const pos=items.slice(0,i).reduce((a,b)=>a+b.length+1,0);draft.focus();draft.setSelectionRange(pos,pos+(items[i]?.length||0));
        };
        $('.rs-commit7').onclick=()=>{
          const ids=$('.rs-draft7').value.trim().split(/\s+/).filter(Boolean);
          if(!ids.length||!manualButton.restorePipes(ids))box7.querySelector('[role=status]').textContent=t('管号不匹配、路径断开或重复，请检查起点和顺序。','Unknown, disconnected or repeated conduit. Check the start and sequence.');
        };
        if(!pipes.length){controls(tabs.profile).innerHTML=`<div class="rs-msg">${t('请从左侧选择管段，点击接入。','Choose the next conduit, then click Append.')}</div>`;return}
      }
      if(!pipes.length){controls(tabs.profile).innerHTML=`<div class="rs-msg">${t('没有可到达的下游节点。','No downstream node available.')}</div>`;return;}
      if(!m.geometryOnly)timeControl();
      side.insertAdjacentHTML('beforeend','<button class="rs-refresh7 rs-wide">'+t('刷新剖面','Refresh profile')+'</button>');
      $('.rs-refresh7').onclick=render;
      side.insertAdjacentHTML('beforeend',`<div class="rs-profile"><b>${t('管道顺序','Conduits')}</b><p>${pipes.map(e=>esc(e.id)).join(' → ')}</p><p class="rs-note">${manual?t('手动选段，节点水头之间为直线连接。','Manual path. Straight segments join reported heads.'):t('按 INP 方向搜索报告内管道，优先连接段数最少的路径。节点水头之间为直线连接。','Follows reported conduits in their INP direction using the fewest links. Straight segments join node heads.')}</p></div>`);
      if(m.geometryOnly){
        const note=side.querySelector('.rs-profile .rs-note');
        note.textContent=t('静态底图按输入标高和管长绘制，未运行水力计算。顶高不详的节点只绘井底。','Geometry follows entered elevations and lengths. No routing. Unknown rims show only the invert.');
        if(m.unknown.length||m.omitted)note.textContent+=' '+t('仅绘管底 ','Invert only ')+m.unknown.length+t(' 条，无法绘制 ',' · omitted ')+m.omitted;
      }
      if(fg&&!m.geometryOnly)side.querySelector('.rs-profile').insertAdjacentHTML('beforeend','<p class="rs-note">'+t('管内着色按端点水头直线裁切，仅为示意，不代表管内实测或淹没深度。','Shading clips the straight head segment at the conduit boundaries. It is schematic, not measured flow or flood depth.')+'</p>');
      const heads=m.geometryOnly?{}:await api('slice',{kind:'node',var:1,index});
      if(serial!==n)return;
      let length=0;
      const nodes=[pipes[0].from,...pipes.map(e=>e.to)];
      const row=nodes.map((v,i)=>{
        if(i)length+=pipes[i-1].p[4];
        return {id:v.id,x:length,z:v.p[1],top:v.p[2]==null?null:v.p[1]+v.p[2],h:m.geometryOnly?null:heads[v.id]};
      });
      const band=pipes.map((e,i)=>[row[i].z+e.p[1],row[i+1].z+e.p[2],e.p[3]]);
      const u=m.vars.node[1].unit;
      const h=[t('节点','Node'),t('里程','Station'),t('井底','Invert'),t('节点顶','Rim'),t('水头','Head')].map((v,i)=>v+(i?' ('+u+')':''));
      const note=m.geometryOnly?t('静态 INP · 未计算','Static INP · no run'):stamp(index);
      const box=controls(station+' → '+end,note+'   ·   '+pipes.length+t(' 条管道',pipes.length===1?' conduit':' conduits'),()=>m.geometryOnly?[h.slice(0,4),...row.map(v=>[v.id,v.x,v.z,v.top])]:[h,...row.map(v=>[v.id,v.x,v.z,v.top,v.h])]);
      const series=[
        {name:t('水力坡线','Hydraulic grade'),color:'#1682c2',data:row.map(v=>[v.x,v.h])},
        {name:t('节点顶标高','Node rim'),color:'#a17d55',data:row.map(v=>[v.x,v.top])},
        {name:t('井底及管道轮廓','Inverts & conduits'),color:'#718797',data:row.map(v=>[v.x,v.z]).concat(band.flatMap(([a,b,d])=>[[0,a],[0,b],[0,a+d],[0,b+d]]))}
      ];
      if(m.geometryOnly)series.shift();
      plot(box,series,{xRange:[0,length],xLabel:h[1],yLabel:t('高程','Elevation')+' ('+u+')',
        manual:({X,Y,txt,s=null,labels=null})=>{
          let shape='';
          if(!s?.pipesOnly)row.forEach((v,i)=>{
            if(!i||v.top==null||row[i-1].top==null)return;
            shape+='<path d="M'+X(row[i-1].x)+' '+Y(row[i-1].top)+'L'+X(v.x)+' '+Y(v.top)+'" stroke="#a17d55" stroke-width="1.5" stroke-dasharray="5 3"/>';
          });
          band.forEach(([a,b,d],i)=>{
            const x=X(row[i].x),r=X(row[i+1].x);
            const poly=(p,q,color,opacity=1)=>'<polygon points="'+x+','+Y(a)+' '+x+','+Y(p)+' '+r+','+Y(q)+' '+r+','+Y(b)+'" stroke="#738899" fill="'+color+'" fill-opacity="'+opacity+'"/>';
            shape+=poly(a+d,b+d,s?.pipe||'#e8eff3');
            if(s&&valid(row[i].h)&&valid(row[i+1].h)){
              // Clip the straight head segment to the interior, including a crossing of crown or invert.
              const ha=row[i].h-a,hb=row[i+1].h-b;
              const at=[0,...(ha===hb?[]:[-ha/(hb-ha),(d-ha)/(hb-ha)]).filter(q=>q>0&&q<1).sort((a,b)=>a-b),1];
              const pts=at.map(q=>(x+q*(r-x))+','+Y(a+q*(b-a)+clamp(ha+q*(hb-ha),0,d)));
              shape+='<polygon points="'+x+','+Y(a)+' '+pts.join(' ')+' '+r+','+Y(b)+'" fill="'+s.water+'" opacity=".44"/>';
            }
          });
          let prev=-Infinity;
          row.forEach(v=>{
            const x=X(v.x);
            if(!s?.pipesOnly&&v.top!=null)shape+=`<path d="M${x} ${Y(v.z)}V${Y(v.top)}" stroke="#7e93a0" stroke-width="6"/>`;
            if(x-prev>Math.max(44,v.id.length*(s?.nodeSize||11)*.7)){
              if(labels)labels(x,Y(v.top??v.z),v.id);
              else shape+=txt(x,Y(v.top)-9,v.id,'middle','#354d60');
              prev=x;
            }
          });
          if(s?.pipesOnly||m.geometryOnly)return shape;
          let d='',start=true;
          row.forEach(v=>{
            if(!valid(v.h)){start=true;return;}
            const x=X(v.x),y=Y(v.h);
            d+=(start?'M':'L')+x+' '+y;start=false;
            shape+=`<circle cx="${x}" cy="${y}" r="3.5" fill="${s?.water||'#1682c2'}"/>`;
          });
          return shape+`<path d="${d}" stroke="${s?.water||'#1682c2'}" stroke-width="${s?.lines[0].width||2.5}" fill="none"/>`;
        },
        tooltip:x=>{
          const v=row.reduce((b,r)=>Math.abs(x-r.x)<Math.abs(x-b.x)?r:b,row[0]);
          if(m.geometryOnly)return {x:v.x,html:'<b>'+esc(v.id)+' · '+fmt(v.x)+' '+esc(u)+'</b><div>'+esc(h[2])+' · '+fmt(v.z)+'</div>'};
          return {x:v.x,html:`<b>${esc(v.id)} · ${fmt(v.x)} ${esc(u)}</b><div>${esc(h[4])} · ${fmt(v.h)}</div><div>${esc(h[2])} · ${fmt(v.z)}</div>`};
        }
      });
    }
    // Only expose report tables when header and row widths match a known
    // layout. The untouched English report remains available in every case.
    function standardTables(rows,titles) {
      const results=[];
      const flow=report.match(/Flow Units\s*\.+\s*(CFS|GPM|MGD|CMS|LPS|MLD)/i)?.[1]?.toUpperCase()||m?.flow;
      if(!flow)return results;
      const si=['CMS','LPS','MLD'].includes(flow),d=si?'mm':'in',z=si?'m':'ft',v=si?'10⁶ L':'10⁶ gal';
      const q=flow, floodDepth=report.match(/Node Flooding Summary[\s\S]{0,760}?Occurrence\s+Volume\s+Depth\s*\r?\n/i);
      const definitions={
        'Subcatchment Runoff Summary':[
          '汇水区|降水量|汇入量|蒸发量|下渗量|径流深|径流总量|径流峰值|径流系数',
          'Subcatchment|Precipitation|Runon|Evaporation|Infiltration|Runoff|Runoff volume|Peak runoff|Runoff coeff.',
          ['',d,d,d,d,d,v,q,'']],
        'LID Performance Summary':[
          '汇水区|LID 设施|总入流|蒸发损失|下渗损失|地表出流|排水出流|初始蓄量|末期蓄量|平衡误差',
          'Subcatchment|LID|Inflow|Evap. loss|Infil. loss|Surface outflow|Drain outflow|Initial storage|Final storage|Error',
          ['','',d,d,d,d,d,d,d,'%']],
        'Node Depth Summary':[
          '节点|类型|平均水深|最大水深|最高水头|峰值日数|峰值时分|输出最大水深',
          'Node|Type|Mean depth|Max depth|Max HGL|Day|Time|Reported max depth',
          ['','',z,z,z,'d','hh:mm',z]],
        'Node Inflow Summary':[
          '节点|类型|最大侧向入流|最大总入流|峰值日数|峰值时分|侧向入流体积|总入流体积|平衡误差',
          'Node|Type|Peak lateral inflow|Peak total inflow|Day|Time|Lateral volume|Total volume|Error',
          ['','',q,q,'d','hh:mm',v,v,'%']],
        'Node Surcharge Summary':[
          '节点|类型|超压时间|高于管顶最大值|低于井口最小值',
          'Node|Type|Surcharge duration|Max above crown|Min below rim',
          ['','','h',z,z]],
        'Node Flooding Summary':[
          '节点|溢流时间|最大溢流量|峰值日数|峰值时分|总溢流体积|'+(floodDepth?'最大积水深度':'最大积水体积'),
          'Node|Time flooded|Max rate|Day|Time|Total flood volume|'+(floodDepth?'Max ponded depth':'Max ponded volume'),
          ['','h',q,'d','hh:mm',v,floodDepth?z:'10³ '+z+'³']],
        'Storage Volume Summary':[
          '设施|平均体积|平均充满率|蒸发损失|渗漏损失|最大体积|最大充满率|峰值日数|峰值时分|最大出流',
          'Storage|Mean volume|Mean full|Evap. loss|Exfil. loss|Max volume|Max full|Day|Time|Peak outflow',
          ['','10³ '+z+'³','%','%','%','10³ '+z+'³','%','d','hh:mm',q]],
        'Pumping Summary':[
          '泵|利用率|启动次数|最小流量|平均流量|最大流量|总泵送体积|耗电量|低于泵曲线|高于泵曲线',
          'Pump|Utilization|Starts|Min flow|Mean flow|Peak flow|Volume|Energy|Below curve|Above curve',
          ['','%','',q,q,q,v,'kWh','%','%']],
        'Outfall Loading Summary':[
          '排口|出流频率|平均流量|最大流量|总出水体积',
          'Outfall|Flow frequency|Mean flow|Max flow|Volume',
          ['','%',q,q,v]],
        'Link Pollutant Load Summary':['管段','Link',[]],
        'Subcatchment Washoff Summary':['汇水区','Catchment',[]],
        'Link Flow Summary':[
          '管段|类型|最大流量绝对值|峰值日数|峰值时分|最大流速绝对值|峰值流量比|最大深度比',
          'Link|Type|Max absolute flow|Day|Time|Max absolute velocity|Flow ratio|Depth ratio',
          ['','',q,'d','hh:mm',z+'/s','','']],
        'Flow Classification Summary':[
          '管道|调整长度比|干管|上游干|下游干|缓流|急流|上游临界|下游临界|正常水深限制|入口控制',
          'Conduit|Length ratio|Dry|Up dry|Down dry|Subcritical|Supercritical|Up critical|Down critical|Normal limited|Inlet control',
          []],
        'Conduit Surcharge Summary':[
          '管道|两端满管|上游满管|下游满管|超过满管正常流量|能力受限',
          'Conduit|Both full|Up full|Down full|Above full normal flow|Capacity limited',
          ['','h','h','h','h','h']]
      };
      const typeNames={JUNCTION:'检查井',OUTFALL:'排口',STORAGE:'调蓄池',DIVIDER:'分流井',PUMP:'泵',CONDUIT:'管道',ORIFICE:'孔口',WEIR:'堰',OUTLET:'出流设施'};
      for(const [key,[cn,en,units]] of Object.entries(definitions)) {
        const offset=rows.findIndex(v=>v.trim()===key);
        if(offset<0)continue;
        const boundary=/^\s*-{10,}\s*$/;
        const block=rows.slice(offset+2,offset+15),begin=block.findIndex(v=>v.trim());
        if(begin<0||!boundary.test(block[begin])&&!/Surcharging occurs|Flooding refers/.test(block[begin]))continue;
        const start=block.findIndex(v=>boundary.test(v)),stop=block.findIndex((v,i)=>i>start&&boundary.test(v));
        if(start<0||stop<0)continue;
        const head=t(cn,en).split('|').map((v,i)=>v+(units[i]?' ('+units[i]+')':''));
        const quality=['Outfall Loading Summary','Link Pollutant Load Summary','Subcatchment Washoff Summary'].includes(key);
        if(quality) {
          const outfall=key==='Outfall Loading Summary';
          const words=block[stop-2].trim().split(/\s+/).slice(outfall?4:0);
          const labels=block[stop-1].trim().split(/\s{2,}/).slice(outfall?5:1);
          if(words.length!==labels.length)continue;
          words.forEach((s,i)=>head.push(s+' ('+labels[i]+')'));
        }
        const data=[];
        let ok=true;
        for(let i=offset+3+stop;i<rows.length&&rows[i].trim();i++) {
          if(boundary.test(rows[i])) {
            if(quality&&rows[i+1]?.trim().startsWith('System '))continue;
            break;
          }
          const fields=rows[i].trim().split(/\s+/);
          if(key==='Link Flow Summary'&&fields.length===6) {
            if(['PUMP','DUMMY'].includes(fields[1]))fields.splice(5,0,'');
            else if(['ORIFICE','WEIR'].includes(fields[1]))fields.splice(5,0,'','');
          }
          if(fields.length>head.length){ok=false;break;}
          if(fields.length<head.length&&key!=='Link Flow Summary'){ok=false;break;}
          while(fields.length<head.length)fields.push('');
          const type=key.startsWith('Node ')&&key!=='Node Flooding Summary'||key==='Link Flow Summary';
          if(type&&zh&&Object.hasOwn(typeNames,fields[1]))fields[1]=typeNames[fields[1]];
          data.push(fields.map((v,i)=>i>=(type||key==='LID Performance Summary'?2:1)&&v!==''&&valid(+v)?+v:v));
        }
        const nodeDepth=key==='Node Depth Summary',nodeFlood=key==='Node Flooding Summary';
        const suspect=nodeDepth && si && /EPA STORM WATER MANAGEMENT MODEL[^\r\n]*\(Build 5\.1\.010\)/i.test(report.slice(0,240)) &&
          /Reported\s*\r?\n[^\r\n]*Max\s+Depth\s*\r?\n[^\r\n]*Meters\s*$/i.test(block.slice(start+1,stop).join('\n'));
        if(suspect)head[7]=t('原报末列 · 单位存疑','RPT last column · unit suspect');
        if(data.length&&ok)results.push({key,title:zh?titles[key]||key:key,head,data,suspect,code:nodeDepth?0:nodeFlood?5:null,flow,z});
      }
      return results;
    }

    const rawDepthNote=t('5.1.010 公制报告的 Reported Max Depth 列存在单位换算问题。点此查看水深汇总，复算后可核对 OUT 记录。','The 5.1.010 metric Reported Max Depth column has a unit conversion issue. Open the summary and rerun to compare OUT peaks.');
    const peakCache=new Map();
    async function showReport(ticket) {
      const box=controls(tabs.report,t('可搜索英文原始报告，点击左侧目录跳转。','Search the original engine report or jump to a section.'));
      if(!report){
        side.innerHTML='';box.innerHTML=`<div class="rs-msg">${t('暂无报告，请运行模型。','Run a simulation to generate a report.')}</div>`;return;
      }
      const titles={
        'Analysis Options':'分析设置','Runoff Quantity Continuity':'径流水量平衡','Flow Routing Continuity':'汇流演算平衡',
        'Runoff Quality Continuity':'径流水质平衡','Quality Routing Continuity':'水质演算平衡',
        'Highest Continuity Errors':'最大连续性误差','Highest Flow Instability Indexes':'最高流量不稳定指数',
        'Time-Step Critical Elements':'时间步长控制要素','Routing Time Step Summary':'演算步长汇总',
        'Subcatchment Runoff Summary':'汇水区径流汇总','Subcatchment Washoff Summary':'汇水区冲刷汇总',
        'Node Depth Summary':'节点水深汇总','Node Inflow Summary':'节点入流汇总','Node Surcharge Summary':'节点超压汇总',
        'Node Flooding Summary':'节点溢流汇总','Storage Volume Summary':'蓄水体积汇总','Outfall Loading Summary':'排口负荷汇总',
        'Link Flow Summary':'管段流量汇总','Flow Classification Summary':'流态分类汇总','Conduit Surcharge Summary':'管道超压汇总',
        'Pumping Summary':'泵站汇总','Link Pollutant Load Summary':'管段污染负荷汇总','LID Performance Summary':'低影响开发设施汇总',
        'Groundwater Continuity':'地下水平衡','Groundwater Summary':'地下水汇总','Snow Pack Continuity':'积雪平衡'
      };
      const rows=report.split(/\r?\n/);
      const tables=standardTables(rows,titles);
      const active=tables.find(v=>v.key===reportSection);
      if(active) {
        let note=t('峰值发生时间相对模拟起点计。','Peak times are relative to the simulation start.'),flag='';
        if(active.code!==null) {
          const depth=active.code===0,unit=depth?active.z:active.flow;
          let pairs=null;
          const col=m?.vars.node.filter(v=>v.code===active.code);
          const expected=depth?unit:({LPS:'L/s',CMS:'m³/s',CFS:'ft³/s',GPM:'gal/min'}[unit]||unit);
          if(m?.job&&active.flow===m.flow&&col.length===1&&col[0].unit===expected) {
            if(!peakCache.has(active.code))peakCache.set(active.code,Promise.resolve().then(()=>api('nodePeaks',{job:m.job,code:active.code})).catch(()=>null));
            pairs=await peakCache.get(active.code);
            if(ticket!==serial||!dom.parentElement)return;
          }
          active.head[depth?3:2]=t('计算峰值 (','Solver peak (')+unit+')';
          const saved=new Map(pairs||[]);
          const at=depth?4:3;
          active.head.splice(at,0,t('记录峰值 OUT','Saved peak OUT')+' ('+unit+')');
          let misses=0,hidden=[];
          for(const row of active.data) {
            const y=saved.get(row[0]);
            if(!valid(y))misses++;
            else if(!depth&&y===0&&row[2]>0)hidden.push(row[0]);
            row.splice(at,0,valid(y)?y:null);
          }
          note=depth?t('计算峰值取全部水力步。井内水深不代表地面积水深度。','Solver peaks cover all routing steps. Node depth does not measure street flooding.'):
            t('计算峰值来自水力步。短时溢流可能落在两个记录时刻之间。','Solver peaks use routing steps. Short flooding events may fall between saved times.');
          if(m?.step&&saved.size)note+=' '+t('OUT 记录间隔 ','OUT interval ')+m.step+' s';
          if(misses)note+=' '+t('空白表示缺少本次同源完整记录。','Blanks indicate no complete series from this run.');
          if(active.suspect)flag=t('5.1.010 公制末列存在换算问题，仅保留原值供核查。请以 OUT 列查看记录峰值。','5.1.010 metric unit conversion issue. The original last column is for reference only. Use OUT for the saved peak.');
          if(hidden.length)flag=t('报告有溢流，记录峰值却为零。请检查记录起点和间隔后复算。','Flooding despite a zero saved peak. Check the reporting start and interval, then rerun.')+'  '+hidden.slice(0,6).join(' · ')+(hidden.length>6?' …':'');
        }
        const body=controls(active.title,note,()=>[active.head,...active.data]);
        if(active.code!==null)body.classList.add('rs-peaks');
        if(flag)body.insertAdjacentHTML('afterbegin','<div class="rs-depth-check">'+esc(flag)+'</div>');
        const inspect=active.code!==null&&m?.job&&window.Station?id=>window.Station.open({job:m.job,text:inp},id):null;
        showTable(body,active.head,active.data,inspect);
        side.innerHTML=`<strong>${t('报告汇总表','Summary tables')}</strong><br><br>`+tables.map((r,i)=>`<button class="rs-find" data-table="${i}" ${active===r?'style="background:#e0f3f0;color:#096c67"':''}>${esc(r.title)}</button>`).join('');
        side.querySelectorAll('button').forEach(b=>b.onclick=()=>{reportSection=tables[+b.dataset.table].key;render();});
        $('.rs-export').insertAdjacentHTML('afterbegin',`<button class="rs-original">${icon('report')}${t('原始报告','Full report')}</button>`);
        $('.rs-original').onclick=()=>{reportSection='';render();};
        if(active.code!==null&&m?.job&&window.Station){
          $('.rs-export').insertAdjacentHTML('afterbegin','<button class="rs-station">'+t('复核节点','Check node')+'</button>');
          const most=active.data.reduce((a,b)=>a[active.code===0?3:2]>=b[active.code===0?3:2]?a:b);
          $('.rs-station').onclick=()=>inspect(most[0])
        }
        return;
      }
      const sections=[];
      rows.forEach((s,i)=>{
        if(/^\s*\*{5}/.test(rows[i-1]||'')&&/^\s*\*{5}/.test(rows[i+1]||'')) {
          const title=s.trim().split(/\s{2,}/)[0];
          if(title&&!/^\*+$/.test(title))sections.push([i,zh?titles[title]||title:title]);
        }else if(/^\s*(ERROR|WARNING)\s+\d+/i.test(s))sections.push([i,s.trim()]);
      });
      side.innerHTML=`<strong>${t('报告目录','Contents')}</strong><br><br>${[[0,t('报告首页','First line')],...sections].map(([i,v])=>`<button class="rs-find" data-row="${i}">${esc(v)}</button>`).join('')}`;
      $('.rs-export').innerHTML=`<button class="rs-action">${icon('save')}${t('导出报告','Save report')}</button>`;
      $('.rs-export button').onclick=()=>save('SWMM-report',report,'rpt');
      fg?.attach($('.rs-export'),main,()=>report,t('运行报告','Status report'),api);
      if(tables.length) {
        $('.rs-export').insertAdjacentHTML('afterbegin',`<button class="rs-report-tables">${icon('table')}${t('查看汇总表','Summary tables')}</button>`);
        $('.rs-report-tables').onclick=()=>{reportSection=tables[0].key;render();};
      }
      box.innerHTML=`<div class="rs-row"><input class="rs-search" type="search" placeholder="${t('搜索英文原文','Find text')}"><span class="rs-note rs-matches"></span>
        <button class="rs-back">${icon('prev')}</button><button class="rs-forward">${icon('next')}</button>
        <button class="rs-errors">${t('错误','Errors')}</button><button class="rs-warnings">${t('警告','Warnings')}</button></div><pre></pre>`;
      const pre=box.querySelector('pre'),search=$('.rs-search');
      if(tables.some(a=>a.suspect))pre.insertAdjacentHTML('beforebegin','<button class="rs-depth-check">'+esc(rawDepthNote)+'</button>');
      const shortcut=box.querySelector('.rs-depth-check');
      if(shortcut)shortcut.onclick=()=>{reportSection='Node Depth Summary';render();};
      pre.textContent=report;
      const jump=i=>{pre.scrollTop=i*parseFloat(getComputedStyle(pre).lineHeight)-36;};
      side.querySelectorAll('button').forEach(b=>b.onclick=()=>jump(+b.dataset.row));
      let hits=[],current=0;
      const find=(pattern=null)=>{
        const s=search.value.toUpperCase();hits=[];current=0;
        if(!s){pre.textContent=report;$('.rs-matches').textContent='';return;}
        pre.innerHTML=rows.map((r,i)=>{
          if(pattern instanceof RegExp?pattern.test(r):r.toUpperCase().includes(s)) {hits.push(i);return '<mark>'+esc(r)+'</mark>';}
          return esc(r);
        }).join('\n');
        advance(0);
      };
      function advance(step){
        if(hits.length){current=(current+step+hits.length)%hits.length;jump(hits[current]);}
        $('.rs-matches').textContent=(hits.length?current+1:0)+' / '+hits.length;
      }
      search.oninput=find;search.onkeydown=e=>{if(e.key==='Enter')advance(e.shiftKey?-1:1);};
      $('.rs-errors').onclick=()=>{search.value='ERROR';find(/^\s*ERROR\s+\d+/i);};
      $('.rs-warnings').onclick=()=>{search.value='WARNING';find(/^\s*WARNING\s+\d+/i);};
      $('.rs-back').onclick=()=>advance(-1);$('.rs-forward').onclick=()=>advance(1);
    }
    async function render() {
      const n=++serial;
      resize?.disconnect();resize=null;redraw=null;
      const top=side.scrollTop;
      nav();main.innerHTML=`<div class="rs-msg">${t('正在读取结果…','Reading results…')}</div>`;
      try {
        if(pane==='report')return await showReport(n);
        if(pane==='profile')return await profile(n);
        const set=pane==='scatter'?picks.slice(0,2):pane==='event'||(pane==='table'&&grouped!=='time')?picks.slice(0,1):picks.slice();
        pickers(set);
        if(pane==='table'&&grouped!=='time')return await snapshot(set[0],n);
        if(pane==='line'||pane==='table')compareButton(set[0]);
        const data=await Promise.all(set.map(values));
        if(serial===n&&dom.parentElement)analyze(set,data);
      }catch(e){
        if(serial===n){main.innerHTML='';warn(e);}
      }finally{if(serial===n)side.scrollTop=top;}
    }
    render();
    return {style(change){if(!redraw||!styles[pane])return;change(styles[pane]);redraw()},destroy(){resize?.disconnect();serial++;dom.remove();}};
  }
  window.Results={mount,graph};
})();
