/* Multi-view study of the current saved OUT. Each chart owns its
   Results.mount state. Shared clocks use saved indices, never elapsed estimates. */
;(() => {
  'use strict';
  const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const clamp=(v,min,max)=>Math.max(min,Math.min(max,v));
  const show=x=>Number.isFinite(x)?String(+x.toPrecision(7)):'—';
  const cell=v=>{
    if(typeof v==='number')return Number.isFinite(v)?String(v):'';
    let text=String(v??'');
    if(/^\s*[=+@-]/.test(text))text="'"+text;
    return '"'+text.replaceAll('"','""')+'"';
  };
  const date=ms=>new Date(ms).toISOString().slice(0,19).replace('T',' ');
  const shape=(type,w,h,n)=>{
    const pad=9,gap=9;
    const cascade=type==='cascade';
    const cols=type==='rows'||cascade?1:type==='columns'?n:n<=1?1:n<=4?2:3;
    const rows=cascade?1:Math.ceil(n/cols),delta=cascade?clamp((h-280)/Math.max(1,n),0,35):0;
    const pw=Math.max(432,Math.floor((w-pad*2-gap*(cols-1))/cols-delta*(n-1)));
    const ph=Math.max(216,Math.floor((h-pad*2-gap*(rows-1))/rows-delta*(n-1)));
    return Array.from({length:n},(_,i)=>({w:pw,h:ph,x:pad+(cascade?i*delta:(i%cols)*(pw+gap)),
      y:pad+(cascade?i*delta:Math.floor(i/cols)*(ph+gap))}));
  };
  function startClock(text) {
    const block=/^\s*\[OPTIONS\]([^\[]*)/im.exec(text||'')?.[1]||'';
    const f=/^\s*START_DATE\s+(\d{1,2})\/(\d{1,2})\/(\d{4})\b/im.exec(block);
    const g=/^\s*START_TIME\s+(\d{1,2}):(\d\d)(?::(\d\d))?/im.exec(block);
    return f?Date.UTC(+f[3],f[1]-1,+f[2],+(g?.[1]||0),+(g?.[2]||0),+(g?.[3]||0)):NaN;
  }

  // Original SWMM 5.1 profile names are double-quoted and right-padded.
  // A long route repeats that name every five links. Keep unrelated and
  // unrecognized lines byte-for-byte at the JS source text level.
  function readProfiles(text,network){
    const lines=[],items=new Map(),lookup=new Map(),eol=text.match(/\r\n|\n|\r/)?.[0]||'\r\n';
    let inside=false,insert=null,stop=null;
    const byID=new Map();
    if(network)for(const n of network.node.values())for(const e of n.edges)byID.set(e.id.toUpperCase(),e);
    for(const match of text.matchAll(/([^\r\n]*)(\r\n|\n|\r|$)/g)){
      if(!match[0])continue;
      const [full,body,ending]=match,index=lines.length,header=/^\s*\[\s*([^\]]+)\]/.exec(body);
      lines.push({full,body,ending});
      if(header){
        const group=header[1].toUpperCase().trim();
        if(inside)insert=index;
        if(group==='END'&&stop===null)stop=index;
        inside=group==='PROFILES';
        continue;
      }
      if(!inside||!body.trim()||body.trimStart()[0]===';')continue;
      const token=/^\s*(?:"((?:""|[^"])*)"|([^\s";]+))(?=\s|;|$)/.exec(body);
      if(!token)continue;
      const name=(token[1]??token[2]).replaceAll('""','"').trim();
      if(!name)continue;
      const remainder=body.slice(token[0].length),semi=remainder.indexOf(';');
      const ids=(semi<0?remainder:remainder.slice(0,semi)).trim().split(/\s+/).filter(Boolean);
      lines[index].comment=semi<0?'':remainder.slice(semi);
      if(!items.has(name))items.set(name,{name,ids:[],lines:[],valid:true});
      const item=items.get(name),key=name.toUpperCase();
      if(lookup.has(key)&&lookup.get(key)!==name){item.valid=false;items.get(lookup.get(key)).valid=false;}
      lookup.set(key,name);
      if(!ids.length||ids.some(id=>/["\[\]]/.test(id)))item.valid=false;
      for(const id of ids)item.ids.push(id);
      item.lines.push(index);
    }
    if(inside)insert=lines.length;
    if(network)for(const item of items.values()){
      const list=[],seen=new Set();
      if(!item.valid)continue;
      let last=null;
      for(const id of item.ids){
        const e=byID.get(id.toUpperCase());
        if(!e||(last&&last!==e.from)||seen.has(e.to.id)||e.from===e.to){item.valid=false;break}
        seen.add(e.from.id);last=e.to;list.push(e);
      }
      if(list.length&&item.valid)item.route={from:list[0].from.id,to:last.id,pipes:list.map(e=>e.id)};
      else item.valid=false;
    }
    return {items,lines,insert,stop,eol,lookup};
  }
  function profileChange(text,book,op,old,name,ids){
    const {items,lines,eol,stop,insert,lookup}=book;
    const t=(cn,en)=>lang==='en'?en:cn;
    const item=op==='add'?null:items.get(old);
    if(op!=='add'&&(!item||!item.valid))throw Error(t('原记录不唯一或路径不可用，已保留原文。','Ambiguous or unavailable route. Source retained.'));
    if(op!=='remove'){
      if(!name||name.length>128||/[;\x00-\x1f\x7f]/.test(name))throw Error(t('请填写名称，不含分号或换行，最多 128 字符。','Supply a name up to 128 characters without semicolons or control characters.'));
      const dupe=lookup.get(name.toUpperCase());
      if(dupe&&dupe!==item?.name)throw Error(t('同名剖面已存在，请改名或明确选用更新。','Name already in use. Choose a different name or update the existing entry.'));
      if(op==='rename')ids=item.ids;
      if(!ids?.length||ids.some(id=>/[\s";\[\]]/.test(id)))throw Error(t('当前剖面路径不完整或管号含特殊分隔符。','Incomplete route or unsupported conduit delimiter.'));
    }
    const prefix='"'+name.padEnd(16,' ').replaceAll('"','""')+'" ';
    const block=[];
    if(op!=='remove')for(let i=0;i<ids.length;i+=5)block.push(prefix+ids.slice(i,i+5).join(' '));
    const data=lines.map(row=>row.full);
    if(item){
      const oldRows=item.lines;
      for(const [i,j] of oldRows.entries()){
        const it=lines[j],tail=it.comment||'';
        const more=i===oldRows.length-1&&block.length>oldRows.length?eol+block.slice(oldRows.length).join(eol):'';
        data[j]=block[i]!==undefined?block[i]+(tail?'  '+tail:'')+more+it.ending:tail?tail+it.ending:'';
      }
    }else{
      const i=insert??stop??lines.length;
      const header=insert===null?'[PROFILES]'+eol+';;Name           Links'+eol+';;-------------- ----------'+eol:'';
      const gap=(i>0&&!lines[i-1].ending?eol:'')+(header&&i>0&&lines[i-1].body.trim()?eol:'');
      data.splice(i,0,gap+header+block.join(eol)+eol);
    }
    const result=data.join('');
    const check=readProfiles(result);
    const got=check.items.get(name);
    if(check.items.size!==items.size+(op==='add'?1:op==='remove'?-1:0)||
       (op!=='remove'&&(!got?.valid||ids.length!==got.ids.length||ids.some((id,i)=>id!==got.ids[i]))))
       throw Error(t('写入核对失败，已保留原记录。','Could not verify the written profile. Input preserved.'));
    return {text:result,block:block.join('\n')};
  }

  const savedRoutes=new WeakMap();
  let desk=null;
  const locks=[];
  let draft=null;
  function geometry(text){
    // No synthetic times or heads. Only explicit INP dimensions are available.
    if(draft?.source===text)return draft.m;
    const rows=Object.create(null);
    let k='';
    for(const line of text.split(/\r?\n/)){
      const s=line.split(';')[0].trim();
      if(!s)continue;
      if(s.startsWith('[')){k=s.replace(/[\[\]]/g,'').toUpperCase();continue}
      if(k)(rows[k]??=[]).push(s.split(/\s+/));
    }
    const option=key=>(rows.OPTIONS||[]).find(([a])=>a.toUpperCase()===key)?.[1]?.toUpperCase();
    const flow=option('FLOW_UNITS')||'CFS',unit=['CFS','GPM','MGD'].includes(flow)?'ft':'m';
    const isElev=option('LINK_OFFSETS')==='ELEVATION';
    const byNode=new Map(),bySection=new Map((rows.XSECTIONS||[]).map(r=>[r[0].toUpperCase(),r]));
    const node=[],link=[],nodeProps=[],linkProps=[],unknown=[];
    let omitted=0;
    for(const section of ['JUNCTIONS','OUTFALLS','STORAGE','DIVIDERS']){
      for(const r of rows[section]||[]){
        const z=Number(r[1]),d=Number(section==='DIVIDERS'?r[({OVERFLOW:4,CUTOFF:5,TABULAR:5,WEIR:7})[r[3]?.toUpperCase()]]:section==='OUTFALLS'?undefined:r[2]);
        if(!Number.isFinite(z)||byNode.has(r[0].toUpperCase()))continue;
        node.push(r[0]);nodeProps.push([0,z,d>0&&Number.isFinite(d)?d:null]);byNode.set(r[0].toUpperCase(),z);
      }
    }
    const standard=new Set(['CIRCULAR','FILLED_CIRCULAR','RECT_CLOSED','RECT_OPEN','TRAPEZOIDAL','TRIANGULAR','PARABOLIC','POWER','RECT_TRIANGULAR','RECT_ROUND','MOD_BASKET','HORIZ_ELLIPSE','VERT_ELLIPSE','ARCH','EGG','HORSESHOE','GOTHIC','CATENARY','SEMIELLIPTICAL','BASKETHANDLE','SEMICIRCULAR','CUSTOM']);
    for(const r of rows.CONDUITS||[]){
      const a=byNode.get(r[1]?.toUpperCase()),b=byNode.get(r[2]?.toUpperCase()),xs=bySection.get(r[0]?.toUpperCase());
      const offset=(v,z)=>v==null||v==='*'?0:Number(v)-(isElev?z:0);
      const d1=offset(r[5],a),d2=offset(r[6],b),length=+r[3];
      if(![a,b,d1,d2,length].every(Number.isFinite)||length<=0){omitted++;continue}
      const type=xs?.[1]?.toUpperCase(),height=Number(xs?.[2]);
      const usable=standard.has(type)&&Number.isFinite(height)&&height>0&&(!['HORIZ_ELLIPSE','VERT_ELLIPSE','ARCH'].includes(type)||Number(xs[3])>0);
      if(!usable)unknown.push(r[0]);
      link.push(r[0]);linkProps.push([0,d1,d2,usable?height:0,length]);
    }
    const m={geometryOnly:true,n:0,start:'',step:0,flow,omitted,unknown,ids:{sub:[],sys:[],node,link},props:{node:nodeProps,link:linkProps},
      vars:{node:[{unit},{unit}],link:[{unit}],sub:[],sys:[]}};
    draft={source:text,m};return m;
  }
  function clearDraft(){desk?.dispose();locks.length=0;draft=null;}

  function archive(){
    const m=(typeof meta!=='undefined'&&meta?.n)?meta:(draft&&draft.source===source?draft.m:null);
    if(!m)return null;
    const routes=Array.from(savedRoutes.get(m)||[],([name,{from,to,pipes}])=>({name,from,to,pipes:pipes?.slice()||null}));
    const styles=window.Flow7Figures?.exportStyles(m)||[],fields=window.Flow7Analytics?.archive(m)||[];
    if(!routes.length&&!styles.length&&!fields.length)return null;
    return {schema:'Flowline.analysis/1',geometryOnly:!!m.geometryOnly,start:m.start,n:m.n,step:m.step,routes,styles,fields};
  }
  function restore(data){
    if(desk)desk.dispose();
    locks.length=0;
    if(!data)return false;
    const m=meta?.n?meta:data.geometryOnly===true?geometry(source):null;
    if(!m||!!data.geometryOnly!==!!m.geometryOnly)return false;
    const must=b=>{if(!b)throw Error('Invalid saved results settings')};
    try{
      must(data.schema==='Flowline.analysis/1'&&m.start===data.start&&m.step===data.step&&m.n===data.n);
      must(Array.isArray(data.routes)&&data.routes.length<=256);
      const saved=new Map(),network=data.routes.length?Results.graph(source,m):null;
      for(const {name,from,to,pipes} of data.routes){
        must(typeof name==='string'&&name.trim()===name&&name.length>0&&name.length<=32&&!/[\x00-\x1f\x7f]/.test(name)&&!saved.has(name));
        must(typeof from==='string'&&typeof to==='string'&&network.starts.includes(from)&&from!==to);
        if(pipes!==null){
          must(Array.isArray(pipes)&&pipes.length>=1&&pipes.length<=m.ids.link.length);
          let node=network.node.get(from.toUpperCase());
          const seen=new Set([from]);
          for(const id of pipes){
            const edge=node.edges.find(e=>e.id===id);
            must(edge&&!seen.has(edge.to.id));
            seen.add(edge.to.id);node=edge.to;
          }
          must(node.id===to);
        }else must(network.paths(from).to.includes(to));
        saved.set(name,{from,to,pipes:pipes?.slice()||null});
      }
      const styles=window.Flow7Figures.readStyles(data.styles);
      const fields=window.Flow7Analytics.decode(m,data.fields);
      savedRoutes.set(m,saved);
      window.Flow7Figures.restore(m,styles);window.Flow7Analytics.restore(m,fields);
      return true;
    }catch{
      if(typeof toast==='function')toast(lang==='en'?'Saved profiles, chart settings or readings did not validate. They were not restored.':'剖面、图表设置或校准读数校验失败，已跳过恢复。',true);
      return false;
    }
  }
  function copyTarget(){
    if(desk?.m.geometryOnly&&desk.dialog.open)return window.Flow7Figures?.copyTarget(desk.root())||null;
    if(typeof meta==='undefined'||!meta?.n)return null;
    const host=document.querySelector('#flow7analytics[open]')||(desk?.m===meta&&desk.lang===lang?desk.root():null)||document.querySelector('#workspace');
    return window.Flow7Figures?.copyTarget(host)||null;
  }
  function open(options={}){
    const t=(z,e)=>lang==='en'?e:z;
    const command=typeof options==='string'?options:options?.type;
    const staticMode=!meta?.n&&['profile','profileStyle','routes'].includes(command);
    if(desk&&(desk.m!==meta&&!(staticMode&&desk.m===draft?.m&&source===draft.source)||desk.lang!==lang))desk.dispose();
    // WebView2 queues the close event. Do not dispatch into a closed desk
    // while that notification is pending. Parked desks are detached.
    if(desk&&!desk.dialog.open&&desk.dialog.isConnected){
      if(!desk.staticMode)locks.length=0;
      desk.dispose();
    }
    if(desk)return desk.launch(command);
    if(command==='close'){locks.length=0;toast(t('当前没有打开的图窗。','No open result windows.'));return true}
    if(document.getElementById('flow7plots'))return;
    if(!staticMode&&!meta?.n||typeof running!=='undefined'&&running){
      toast(t('请先运行工程，再并排查看本次保存结果。','Run the project before arranging its saved results.'),true);return;
    }
    const inp=typeof source==='string'?source:'',m=staticMode?geometry(inp):meta,report=typeof runData!=='undefined'?runData?.report||'':'';
    if(staticMode&&!m.ids.link.length){
      toast(t('请在 INP 中提供管道、管长及两端井底标高。','Add conduits with length and endpoint invert elevations.'),true);
      return;
    }
    const request=typeof options==='string'?options:options?.type;
    if(!savedRoutes.has(m))savedRoutes.set(m,new Map());
    const profiles=savedRoutes.get(m);
    const base=Date.parse(m.start+'Z'),dt=m.step*1000,start=startClock(inp);
    const stamp=i=>staticMode?t('未计算','No run'):date(base+dt*i),indexOf=str=>(Date.parse(str.replace(' ','T')+'Z')-base)/dt;
    const kinds={sys:t('全系统','System'),sub:t('子汇水区','Subcatchment'),node:t('节点','Node'),link:t('管段','Link')};
    const defaults={sys:4,sub:4,node:0,link:0},names={line:t('过程线','Time series'),scatter:t('散点图','Scatter'),
      profile:t('纵剖面','Profile'),object:t('单对象 · 多变量','One object · variables'),variable:t('单变量 · 多对象','One variable · objects'),
      snapshot:t('时刻快照','Snapshot'),bars:t('对象排行','Ranking'),freq:t('超越频率','Exceedance'),
      stats:t('描述统计','Statistics'),event:t('阈值事件','Threshold events'),report:t('运行报告','Run report')};
    if(staticMode)for(const k of Object.keys(names))if(k!=='profile')delete names[k];
    const available=Object.keys(kinds).filter(k=>m.ids[k]?.length&&m.vars[k]?.length);
    const valid=i=>Number.isInteger(i)&&i>=0&&i<m.n;
    const current=document.querySelector('#workspace .rs-pick'),getPick=k=>current?.querySelector('[data-field="'+k+'"]')?.value;
    const mapPick=typeof cart!=='undefined'&&typeof page!=='undefined'&&page==='map'?cart.access7?.()?.sel:null;
    const initial=options?.focus||(mapPick&&m.ids[mapPick.t]?.includes(mapPick.id)?{kind:mapPick.t,id:mapPick.id,var:cart.kind===mapPick.t?cart.variable:defaults[mapPick.t]}:{kind:getPick('kind'),id:getPick('id'),var:+getPick('var')});
    function pick(p,other=false){
      const types=available.filter(k=>!other||k!=='sys');
      const kind=types.includes(p?.kind)?p.kind:types[0];
      if(!kind)return null;
      const id=m.ids[kind].includes(p?.id)?p.id:m.ids[kind][0];
      const v=kind===p?.kind&&m.vars[kind][p.var]?+p.var:m.vars[kind][defaults[kind]]?defaults[kind]:0;
      return {kind,id,var:v};
    }
    if(!pick(initial,true))delete names.variable;
    const opts=(items,selected)=>items.map(([k,label])=>'<option value="'+esc(k)+'"'+(String(k)===String(selected)?' selected':'')+'>'+esc(label)+'</option>').join('');
    const btn=(action,text,tip=text,cls='')=>'<button type="button" data-p7="'+action+'" title="'+esc(tip)+'" aria-label="'+esc(tip)+'" class="'+cls+'">'+esc(text)+'</button>';
    const dlg=document.createElement('dialog');
    dlg.id='flow7plots';dlg.setAttribute('aria-label',t('多图工作区','Plot workspace'));
    dlg.innerHTML='<div class="fp7head"><strong>'+t('多图工作区','Plot workspace')+'</strong><select id="fp7type" aria-label="'+t('窗口内容','View type')+'">'+opts(Object.entries(names),'line')+'</select>'+
      btn('add',t('＋ 新建','＋ Add'),t('新增结果窗口','Add a result view'),'fp7primary')+'<i></i>'+
      btn('tile',t('平铺','Tile'))+btn('rows',t('纵向','Rows'))+btn('columns',t('并列','Columns'))+btn('cascade',t('层叠','Cascade'))+
      btn('sheet',t('图表快照','Snapshot'),t('导出本页各窗口的可打印 HTML','Save printable HTML of these views'))+
      btn('park',t('收起','Keep'),t('暂存图窗，重开工作区时恢复','Keep these panels until the run or language changes'))+btn('all',t('关闭全部','Close all'))+btn('exit','×',t('退出多图','Exit workspace'),'fp7exit')+'</div>'+
      '<section class="fp7time"><label><input type="checkbox" id="fp7link" checked>'+t('同步时刻','Link time')+'</label>'+
      btn('prev','‹',t('上一时刻','Previous time'))+'<input id="fp7time" type="range" min="0" max="'+(m.n-1)+'" value="0" aria-label="'+t('保存时刻','Saved time')+'">'+btn('next','›',t('下一时刻','Next time'))+
      '<output id="fp7stamp"></output><input type="number" id="fp7index" min="1" max="'+m.n+'" step="1" value="1" aria-label="'+t('报告序号','Report index')+'"><span> / '+m.n+'</span></section>'+
      '<div id="fp7stage"><div id="fp7empty">'+t('选择图表或报告，点「新建」开始。','Choose a report type and select Add.')+'</div></div>'+
      '<footer><div id="fp7tabs"></div><div id="fp7hint" role="status"></div></footer>';
    document.body.append(dlg);
    const $=k=>dlg.querySelector(k),stage=$('#fp7stage'),tabs=$('#fp7tabs');
    const top=k=>dlg.querySelector('[data-p7="'+k+'"]');
    let clock=0,z=5,serial=0,mode='tile',focused=null,panels=[],full=null,disposed=false,observer=null;
    const different=()=>staticMode?meta?.n||source!==inp:m!==meta;
    const stale=()=>disposed||different()||(!dlg.open&&!parked);
    if(staticMode){
      dlg.classList.add('fp7static');
      $('.fp7time').insertAdjacentHTML('beforeend','<strong class="fp7draft">'+t('INP 静态剖面 · 只绘输入几何，不含水位。修改后重开。未明确的顶高留空。','Static INP section · Geometry only. Reopen after edits. No heads or inferred rim heights.')+'</strong>');
      top('park').hidden=true;
    }
    const hint=text=>{$('#fp7hint').textContent=text;$('#fp7hint').title=text;};
    const guide=()=>hint(staticMode?t('静态剖面只使用当前输入；未给断面时仅绘管底。','Static profiles use the current INP. Missing sections show only inverts.'):t('点击曲线、散点或表格行同步时刻。双击标题放大。','Click a series, point or time row to sync. Double-click a title to expand.'));
    const err=e=>{if(dlg.open)hint(e?.message||String(e));};
    const invoke=async(method,args)=>{
      if(stale())throw Error(t('结果已变化，请重新打开。','Run changed. Reopen this view.'));
      const data=await api(method,args);
      if(stale())throw Error(t('结果已变化，请重新打开。','Run changed. Reopen this view.'));
      return data;
    };
    const drawFrame=(p,r)=>{
      p.rect={...r};
      p.box.classList.toggle('fp7small',r.h<396);
      p.box.classList.toggle('fp7tiny',r.h<284);
      Object.assign(p.box.style,{left:r.x+'px',top:r.y+'px',width:r.w+'px',height:r.h+'px'});
    };
    function chrome(){
      $('#fp7empty').hidden=!!panels.length;
      for(const k of ['rows','columns','tile','cascade']){
        top(k).disabled=!panels.length;
        top(k).setAttribute('aria-pressed',String(mode===k&&!full));
      }
      top('sheet').disabled=top('all').disabled=!panels.length;top('add').disabled=panels.length>=6;
      top('add').title=panels.length>=6?t('最多六个窗口。关闭一个后可再添加。','Six views maximum. Close one to add another.'):t('新增结果窗口','Add a result view');
      for(const p of panels){
        const label=(p.lock?t('锁定 · ','Locked · '):'')+(p.label||names[p.type]);
        p.action('hold').hidden=staticMode||!window.Flow7Figures||!['line','freq','profile','scatter'].includes(p.type);
        p.action('hold').setAttribute('aria-pressed',String(!!p.lock));
        p.action('hold').textContent=p.lock?t('解除','Unlock'):t('锁图','Lock');
        p.action('hold').title=p.lock?t('查看当前运行','Show current run'):t('锁住图形，重算后对照','Lock this plot for comparison after a rerun');
        p.action('edit').disabled=!!p.lock;
        p.tab.textContent=p.num+' · '+label;
        p.tab.title=p.tab.textContent;
        p.tab.setAttribute('aria-pressed',String(focused===p));
        p.box.classList.toggle('fp7active',p===focused);
        p.box.hidden=!!full&&full!==p;
        p.title.textContent=label;
        p.title.title=label;
        p.box.setAttribute('aria-label',label);
        p.action('max').textContent=full===p?'▣':'□';
        p.action('max').title=full===p?t('还原','Restore'):t('最大化','Maximize');
        p.action('max').setAttribute('aria-label',p.action('max').title);
        p.action('pin').setAttribute('aria-pressed',String(p.fixed));
        p.action('pin').textContent=p.fixed||!$('#fp7link').checked?t('独立','Local'):t('联动','Linked');
        p.action('pin').disabled=!!p.lock||!$('#fp7link').checked;
        p.action('pin').title=p.fixed?t('接回公共时钟','Reconnect clock'):t('此窗使用独立时刻','Detach from shared time');
        p.action('pin').setAttribute('aria-label',p.action('pin').title);
      }
    }
    const place=type=>{
      mode=type;full=null;
      stage.scrollLeft=stage.scrollTop=0;
      const rects=shape(type,stage.clientWidth-8,stage.clientHeight-8,panels.length);
      panels.forEach((p,i)=>drawFrame(p,rects[i]));
      chrome();
    };
    function maximize(p){
      if(full===p){
        full=null;drawFrame(p,p.restore);chrome();
        p.box.scrollIntoView({block:'nearest',inline:'nearest'});return;
      }
      if(full)drawFrame(full,full.restore);
      full=p;p.restore={...p.rect};
      stage.scrollTop=stage.scrollLeft=0;
      drawFrame(p,{x:7,y:7,w:stage.clientWidth-14,h:stage.clientHeight-14});chrome();
    }
    function focus(p){
      if(full&&full!==p)maximize(p);
      focused=p;p.box.style.zIndex=String(++z);
      chrome();
    }
    const byTime=p=>p.type==='object'||p.type==='variable';
    function updateTop(){
      $('#fp7time').value=clock;$('#fp7stamp').textContent=stamp(clock);$('#fp7index').value=clock+1;
      top('prev').disabled=clock<=0;top('next').disabled=clock>=m.n-1;
    }
    function setClock(i,from=null){
      if(!valid(i))return;
      const local=from?.fixed||from&&!$('#fp7link').checked;
      if(!local){clock=i;updateTop();}
      for(const p of panels){
        if(local?p!==from:$('#fp7link').checked?p.fixed:p!==focused)continue;
        p.i=i;refreshTime(p);
      }
    }
    const fmtTime=i=>m.n*m.step<86400&&stamp(0).slice(0,10)===stamp(m.n-1).slice(0,10)?stamp(i).slice(11):stamp(i);
    function refreshTime(p){
      if(p.lock)return;
      const i=p.i,tag=p.body.querySelector('.rs-clock');
      if(tag&&+tag.value!==i){
        tag.value=i;tag.onchange({target:tag});
        return;
      }
      if(byTime(p)){if(p.jump)p.jump(i);return;}
      const el=p.body.querySelector('.rs-chart'),svg=el?.querySelector('svg');
      const pop=el?.querySelector('.rs-pop');
      if(pop)pop.hidden=true;
      p.readout.textContent='';
      if(!svg||!['scatter','line'].includes(p.type))return;
      if(el.pieClock7){
        el.pieClock7(i);
        p.readout.textContent=fmtTime(i)+' · '+t('饼图按所选时刻计算','Share at selected time');
        return;
      }
      const first=p.begin,last=p.end;
      const inRange=i>=first&&i<=last;
      const vars=picks(p);
      const series=vars.map(v=>p.series.get(JSON.stringify(v)));
      const read=series.map((arr,j)=>show(arr?.[i])+' '+m.vars[vars[j].kind][vars[j].var].unit);
      p.readout.textContent=fmtTime(i)+'   ·   '+(inRange?read.join('   /   '):t('所选时段外','Outside window'));
      p.readout.title=p.readout.textContent;
      const node=svg.querySelector('.rs-cross');
      if(!node||!inRange){if(node)node.setAttribute('d','');return;}
      if(p.type==='line'){
        const W=+svg.getAttribute('width'),H=+svg.getAttribute('height');
        const L=68,R=W-(new Set(vars.map(v=>m.vars[v.kind][v.var].unit)).size>1?72:38);
        if(svg.fg7){
          const fg=svg.fg7,x=fg.X(i-first);
          node.setAttribute('d',x<fg.L||x>fg.R?'':'M'+x+' '+fg.T+'V'+fg.B);
          return;
        }
        const x=L+(R-L)*(last===first?.5:(i-first)/(last-first));
        node.setAttribute('d','M'+x+' 26V'+(H-43));
      }else{
        const dot=pointAt(p,svg,i);
        node.setAttribute('d',dot?'M'+(dot.x-6)+' '+dot.y+'a6 6 0 1 0 12 0a6 6 0 1 0 -12 0':'');
      }
    }
    function picks(p){
      return [...p.body.querySelectorAll('.rs-pick')].map(box=>{
        const field=k=>box.querySelector('[data-field="'+k+'"]')?.value;
        return {kind:field('kind'),id:field('id')||m.ids[field('kind')]?.[0],var:+field('var')};
      }).filter(q=>q.kind&&q.id&&Number.isInteger(q.var));
    }
    function pointAt(p,svg,i){
      // Match Results.plot's native-value linear scale. No interpolation on
      // the time axis. A highlighted sample can be absent from a thinned SVG.
      const axes=picks(p).map(v=>p.series.get(JSON.stringify(v)));
      if(axes.length!==2||!axes.every(a=>Number.isFinite(a?.[i])))return;
      const [x,y]=axes,W=+svg.getAttribute('width'),H=+svg.getAttribute('height');
      if(svg.fg7){
        const g=svg.fg7,u=g.X(x[i]),v=g.Y(y[i]);
        return u>=g.L&&u<=g.R&&v>=g.T&&v<=g.B?{x:u,y:v}:null;
      }
      let l=Infinity,r=-Infinity,b=Infinity,t=-Infinity;
      for(let j=p.begin;j<=p.end;j++)if(Number.isFinite(x[j])&&Number.isFinite(y[j])){
        l=Math.min(l,x[j]);r=Math.max(r,x[j]);b=Math.min(b,y[j]);t=Math.max(t,y[j]);
      }
      if(l===r){l-=.5;r+=.5;}
      if(b===t){
        const d=Math.abs(b)*.12;if(!d)t=1;else{b-=d;t+=d;}
      }else{
        const d=(t-b)*.1;
        b=b>=0&&b<d?0:b-d;t=t<=0&&t>-d?0:t+d;
      }
      return {x:68+(W-106)*(x[i]-l)/(r-l),y:H-43-(H-69)*(y[i]-b)/(t-b)};
    }
    function adjust(p){
      if(p.removed||p.lock||byTime(p))return;
      const svg=p.body.querySelector('.rs-chart svg');
      if(svg){
        if(p.type==='line'&&Number.isFinite(start)){
          const height=+svg.getAttribute('height');
          // Use the same evenly spaced report indices as the source plot.
          const twoAxes=new Set(picks(p).map(v=>m.vars[v.kind][v.var].unit)).size>1;
          const dx=(+svg.getAttribute('width'))-(twoAxes?72:38)-68;
          if(svg.fg7)for(const text of svg.querySelectorAll('[data-x7],[data-x-title7]')){
            text.dataset.clockLabel??=text.textContent;
            const index=p.begin+Number(text.dataset.x7);
            const label=!p.elapsed?text.dataset.clockLabel:!text.hasAttribute('data-x7')?
              t('从模拟起点算起 (h)','Elapsed since start (h)'):show((base+dt*index-start)/3600000);
            if(text.textContent!==label)text.textContent=label;
          }
          else for(const text of svg.querySelectorAll('text')){
            if(![height-26,height-3].includes(+text.getAttribute('y')))continue;
            text.dataset.clockLabel??=text.textContent;
            const i=p.begin+Math.round(((+text.getAttribute('x'))-68)/dx*(p.end-p.begin));
            const next=!p.elapsed?text.dataset.clockLabel:+text.getAttribute('y')===height-3?
              t('从模拟起点算起 (h)','Elapsed since start (h)'):show((base+dt*i-start)/3600000);
            if(text.textContent!==next)text.textContent=next;
          }
        }
        if(p.box.classList.contains('fp7tiny')&&!svg.hasAttribute('data-pie7')){
          // Compact panels use proportional viewboxes. Position the pointer
          // cursor against the full plot rather than letterbox margins.
          svg.setAttribute('preserveAspectRatio','none');
        }else svg.removeAttribute('preserveAspectRatio');
        if(p.type==='scatter'&&svg!==p.scatterSvg){
          // Points overlap close to the axes. Preserve the actual rendered
          // point's index, including any stride used for long series.
          const axes=picks(p).map(v=>p.series.get(JSON.stringify(v)));
          if(axes.length===2&&axes.every(Array.isArray)){
            const list=[];
            for(let i=p.begin;i<=p.end;i++)if(axes.every(a=>Number.isFinite(a[i])))list.push(i);
            const stride=Math.max(1,Math.ceil(list.length/(+svg.getAttribute('width')*3)));
            const points=svg.querySelectorAll(svg.fg7?'[data-point7]':'circle');
            if(svg.fg7){
              points.forEach(node=>{const i=list[+node.dataset.point7];if(valid(i))node.dataset.fp7point=String(i)});
              p.scatterSvg=svg;
            }else if(points.length===Math.ceil(list.length/stride)){
              points.forEach((node,j)=>{node.dataset.fp7point=String(list[j*stride]);});
              p.scatterSvg=svg;
            }
          }
        }
        if(svg.fg7){
          const s=svg.fg7.style;
          p.box.querySelector('.fp7color').value=s.lines[0].color;
          p.box.querySelector('.fp7grid').checked=s.axes[1].grid;
          p.box.querySelector('.fp7thick').checked=s.lines[0].width>=3;
        }else{
        const grad=svg.querySelector('linearGradient[id="rs-shade"]');
        if(grad){
          grad.id='fp7grad'+p.num;
          for(const el of svg.querySelectorAll('[fill="url(#rs-shade)"]'))el.setAttribute('fill','url(#'+grad.id+')');
        }
        for(const el of svg.querySelectorAll('path[stroke="#dce6ec"]'))el.style.opacity=p.grid?'1':'0';
        if(p.type!=='profile'){
          for(const el of svg.querySelectorAll('path[stroke-linejoin="round"]'))el.setAttribute('stroke-width',p.bold?'3.5':'2.2');
          for(const el of svg.querySelectorAll('path[stroke],circle[fill]')){
            const prop=el.localName==='path'?'stroke':'fill';
            if(!el.dataset.original)el.dataset.original=el.getAttribute(prop);
            if(el.dataset.original==='#087e78')el.setAttribute(prop,p.color);
            if(el.localName==='circle')el.setAttribute('r',p.bold?'4.3':'3');
          }
          const swatch=p.body.querySelector('.rs-key .rs-dot');
          if(swatch)swatch.style.background=p.color;
          for(const stop of svg.querySelectorAll('linearGradient stop'))stop.setAttribute('stop-color',p.color);
        }else for(const el of svg.querySelectorAll('path[stroke="#1682c2"]'))el.setAttribute('stroke-width',p.bold?'4':'2.5');
        }
      }
      const clock=p.body.querySelector('.rs-clock');
      const name=p.body.querySelector('.rs-title')?.textContent;
      if(name)p.tab.title=name;
      if(clock&&+clock.value!==p.i&&!p.syncing){
        p.syncing=true;try{refreshTime(p);}finally{p.syncing=false;}
      }else if(!clock)refreshTime(p);
    }
    let network=null,book=null;
    function fileInfo(){
      if(!book){network=Results.graph(inp,m);book=readProfiles(inp,network)}
    }

    function writeProfile(appName,record,route){
      if(stale()||document.getElementById('f7profileFile'))return;
      const records=[...book.items.values()],existing=records.filter(r=>r.route);
      const d=document.createElement('dialog');
      d.className='f7fig';d.id='f7profileFile';
      const names=existing.map(r=>[r.name,r.name]);
      const labels=[['add',t('新增一条','Add new')],...(existing.length?[
        ['update',t('更新路径','Update route')],['rename',t('只更名','Rename only')],['remove',t('移除路径','Remove route')]]:[])];
      d.innerHTML='<header>'+t('写入当前模型的 [PROFILES]','Write [PROFILES] to current model')+'</header>'+
         '<main><label>'+t('操作','Action')+'<select data-mode>'+opts(labels,record?'update':'add')+'</select></label>'+
         '<label>'+t('原剖面','Original')+'<select data-original>'+opts(names,record)+'</select></label>'+
         '<label class="fgspan">'+t('剖面名称','Profile name')+'<input data-name maxlength="128"></label>'+
         '<p data-count></p><pre class="fgspan" data-preview></pre><p>'+
           t('应用将更新模型文本、关闭图窗并清空当前计算结果。可撤销。要写入文件，请随后使用「保存」或「另存」。','Apply updates model text, closes plots and invalidates results. You can undo. Use Save or Save As afterwards to write the file.')+
         '</p></main><section role="alert"></section><footer><button data-cancel>'+t('取消','Cancel')+'</button>'+
         '<button data-commit class="fgok">'+t('应用到模型','Apply to model')+'</button></footer>';
      const q=k=>d.querySelector(k),original=q('[data-original]'),name=q('[data-name]'),mode=q('[data-mode]');
      name.value=appName||'';
      const resolve=()=>{
        const old=original.value;
        const ids=route.pipes||(route.from&&route.to?network.paths(route.from).path(route.to).map(e=>e.id):[]);
        return profileChange(inp,book,mode.value,old,mode.value==='update'?old:name.value.trim(),ids);
      };
      const message=txt=>q('section').textContent=txt;
      function preview(){
        original.disabled=mode.value==='add';
        name.disabled=['remove','update'].includes(mode.value);
        if(name.disabled)name.value=original.value;
        q('[data-count]').textContent=t('原有记录 ','Existing profiles ')+records.length+
          (existing.length<records.length?t(' · 不可用的记录保留原文 ',' · Unavailable records preserved ')+(records.length-existing.length):'');
        let body='';
        try{
          const result=resolve();
          body=mode.value==='remove'?t('将移除此名称的全部路径行，保留备注。','Remove all rows for this name and preserve comments.')+'\n'+
            book.items.get(original.value).lines.map(i=>book.lines[i].body).join('\n'):result.block;
          q('[data-commit]').disabled=result.text===inp;
          message(result.text===inp?t('文本未改变。','No changes.'):
             name.value.includes('"')?t('名称内双引号将写成两个双引号，跨软件解析待核对。','Quotes inside names use doubled quotes. Verify in other software.'):'');
        }catch(e){message(e.message);q('[data-commit]').disabled=true;}
        q('[data-preview]').textContent=body;
      }
      // Do not leave an inert duplicate ID behind while a hidden/occluded
      // WebView defers the queued close event. New profiles may open at once.
      const finish=()=>{if(d.open)d.close();d.remove()};
      q('[data-cancel]').onclick=finish;
      d.oncancel=e=>{e.preventDefault();finish()};
      q('[data-commit]').onclick=()=>{
        try{
          if(!d.open||stale()||typeof source!=='string'||source!==inp||typeof edit!=='function'||typeof running!=='undefined'&&running)
            throw Error(t('当前工程或运行状态已变，请重新打开。','Model or run status changed. Reopen the profile.'));
          const result=resolve();
          if(result.text===inp)return;
          finish();dispose();edit(result.text,true);
          toast(t('已更新 [PROFILES]。请保存或另存模型。','[PROFILES] updated. Save or save as to keep it.'));
        }catch(e){message(e.message)}
      };
      mode.onchange=()=>{if(mode.value==='add')name.value=appName||'';else if(mode.value==='rename')name.value=original.value;preview()};
      original.onchange=()=>{if(mode.value==='rename')name.value=original.value;preview()};
      name.oninput=name.onchange=preview;
      d.onkeydown=e=>e.stopPropagation();d.onclose=()=>d.remove();
      document.body.append(d);preview();d.showModal();
    }

    function updateProfiles(){
      for(const p of panels){
        const select=p.box.querySelector('.fp7routes');
        if(!select||p.type!=='profile')continue;
        fileInfo();
        select.innerHTML=opts([['',t('已存剖面 · 工程','Saved profiles')],...[...profiles.keys()].map(k=>[k,k])],p.routeName||'');
        if(book.items.size){
          const opt=document.createElement('optgroup');opt.label='INP · [PROFILES]';
          for(const [label,r] of book.items){
            const item=document.createElement('option');
            item.value='file:'+label;item.dataset.origin='inp';item.textContent=label+(r.route?'':t(' · 不可用',' · unavailable'));
            item.disabled=!r.route;item.title=r.route?r.ids.join(' → '):t('无法用当前管网顺向连通，保留原文。','Unavailable for this model. Preserved as entered.');
            opt.append(item);
          }
          select.append(opt);if(p.inpProfile){const picked=[...opt.children].find(o=>o.value==='file:'+p.inpProfile);if(picked)picked.selected=true}
        }
        p.box.querySelector('[data-p7=forget]').disabled=!!p.inpProfile||!profiles.has(select.value);
      }
    }
    function routeUI(p,tools){
      const target=tools.querySelector('.fp7profiles');
      const select=target.querySelector('select'),name=target.querySelector('input');
      const detail=()=>({pipes:JSON.parse(p.body.querySelector('.rs-manual7')?.dataset.path||'null'),from:p.body.querySelector('.rs-start')?.value,to:p.body.querySelector('.rs-end')?.value});
      const forget=target.querySelector('[data-p7=forget]');
      select.onchange=()=>{
        const isFile=select.selectedOptions[0]?.dataset.origin==='inp';
        const value=isFile?select.value.slice(5):select.value,route=isFile?book.items.get(value)?.route:profiles.get(value);
        p.inpProfile=isFile?value:'';p.routeName=isFile?'':value;
        name.value=value;forget.disabled=isFile||!route;
        if(!route)return;
        for(const [field,id] of [['start',route.from],['end',route.to]]){
          const picker=p.body.querySelector('.rs-'+field);
          if(!picker||![...picker.options].some(o=>o.value===id)){
            hint(t('当前模型未找到剖面。','This route is unavailable.'));return;
          }
          picker.value=id;picker.dispatchEvent(new Event('change'));
        }
        if(route.pipes?.length&&!p.body.querySelector('.rs-manual7')?.restorePipes?.(route.pipes)){hint(t('路径中的管段不可用。','Conduit missing on saved route.'));return}
        p.label=value;tools.querySelector('.fp7name').value=value;chrome();
      };
      target.querySelector('[data-p7=inp]').onclick=()=>{
        fileInfo();writeProfile(name.value.trim(),p.inpProfile,detail());
      };
      target.querySelector('[data-p7=store]').onclick=()=>{
        const value=name.value.trim(),route=detail();
        if(!value||/[\x00-\x1f\x7f]/.test(value)||!route.from||!route.to||route.pipes?.length===0){hint(t('填写名称并选取可达的上下游节点。','Name a route with accessible endpoints.'));return;}
        if(value.length>32){hint(t('工程包名称上限 32 字符。','Maximum 32 characters for workspace names.'));return;}
        if(profiles.size>=256&&!p.routeName){hint(t('已达 256 条剖面的上限。','Limit of 256 profiles reached.'));return;}
        if(profiles.has(value)&&value!==p.routeName){hint(t('此名称已使用，请另取名称。','Name already in use.'));return;}
        if(p.routeName&&p.routeName!==value){
          const old=p.routeName;
          for(const other of panels)if(other.routeName===old)other.routeName=value;
          profiles.delete(old);
        }
        p.inpProfile='';profiles.set(value,route);p.routeName=value;p.label=value;
        tools.querySelector('.fp7name').value=value;
        updateProfiles();chrome();hint(staticMode?t('已暂存静态剖面，另存工程包可保留。计算后按实际结果重新选取。','Stored with this static input. Save a workspace to retain it. Select again after a run.'):t('已暂存。另存工作区可保留当前剖面。','Stored. Save a workspace to keep this route.'));
      };
      forget.onclick=()=>{
        if(!profiles.has(select.value))return;
        const old=select.value;
        // Remove only the session shortcut, and keep the displayed section.
        profiles.delete(old);
        for(const other of panels)if(other.routeName===old)other.routeName='';
        name.value='';updateProfiles();hint(t('已移除临时名称，当前剖面保留。','Name detached. The section remains open.'));
      };
      updateProfiles();
    }
    function embed(p,config){
      const {kind,id,var:v}=config;
      const loader=async(method,args)=>{
        if(p.removed)return null;
        if(!window.Flow7Figures&&method==='saveText'&&args.ext==='svg'){
          args={...args,text:args.text.replaceAll('fill="#087e78"','fill="'+p.color+'"')};
        }
        const data=await invoke(method,args);
        if(method==='series'&&Array.isArray(data)){
          const tag=JSON.stringify({kind:args.kind,id:args.id,var:args.var});
          p.series.set(tag,data);
          if(p.series.size>12)p.series.delete(p.series.keys().next().value);
        }
        return data;
      };
      p.instance=Results.mount(p.body,{meta:m,api:loader,lang,report,inp,focus:{kind,id,var:v},
        selectionHost:{clock:Number.isFinite(start),elapsed:()=>!!p.elapsed,
          active:()=>!p.removed&&!p.lock&&!stale(),
          commit(a,b,elapsed){
            p.begin=a;p.end=b;p.elapsed=!!elapsed;
            p.box.querySelector('.fp7elap').checked=p.elapsed;
          }}});
      const pane=['snapshot','bars'].includes(p.type)?'table':p.type;
      if(!staticMode&&pane!=='line')p.body.querySelector('[data-tab="'+pane+'"]').click();
      if(['snapshot','bars'].includes(p.type)){
        const select=p.body.querySelector('.rs-mode');
        select.value=p.type==='bars'?'bars':'objects';select.dispatchEvent(new Event('change'));
      }
      p.watch=new MutationObserver(records=>{
        if(records.some(r=>!r.target.closest?.('.rs-pop')&&!r.target.closest?.('.rs-pages')))adjust(p);
      });
      p.watch.observe(p.body,{childList:true,subtree:true});
      adjust(p);
      p.body.addEventListener('change',e=>{
        if(e.target.matches('.rs-clock'))setClock(+e.target.value,p);
        if(e.target.matches('.rs-start,.rs-end')&&e.isTrusted){
          if(p.routeName&&p.label===p.routeName||p.inpProfile&&p.label===p.inpProfile){p.label='';p.box.querySelector('.fp7name').value='';}
          p.routeName=p.inpProfile='';p.box.querySelector('.fp7profiles input').value='';updateProfiles();chrome();
        }
      },true);
      p.body.addEventListener('pieclock7',e=>setClock(e.detail,p));
      p.body.addEventListener('routechanged7',()=>{
        if(p.routeName&&p.label===p.routeName||p.inpProfile&&p.label===p.inpProfile)p.label=p.box.querySelector('.fp7name').value='';
        p.routeName=p.inpProfile='';p.box.querySelector('.fp7profiles input').value='';updateProfiles();chrome();
      });
      p.body.addEventListener('pointerout',e=>{
        const chart=e.target.closest('.rs-chart');
        if(chart&&!chart.contains(e.relatedTarget))queueMicrotask(()=>refreshTime(p));
      });
      p.body.addEventListener('click',e=>{
        if(e.target.closest('.rs-before,.rs-after')){
          setClock(clamp(p.i+(e.target.closest('.rs-after')?1:-1),0,m.n-1),p);
        }else if(e.target.closest('.rs-range,.rs-full')){
          const from=p.body.querySelector('.rs-from'),to=p.body.querySelector('.rs-to');
          if(from&&to){const a=Math.ceil(indexOf(from.value)),b=Math.floor(indexOf(to.value));
            if(valid(a)&&valid(b)&&a<=b){p.begin=a;p.end=b;}}
        }else if(e.target.closest('.rs-chart')&&['line','scatter'].includes(p.type)){
          const canvas=e.target.closest('.rs-chart');
          if(p.type==='scatter'&&e.target.hasAttribute('data-fp7point')){
            setClock(+e.target.dataset.fp7point,p);return;
          }
          if(!canvas.onpointermove)return;
          canvas.onpointermove(e);
          const pop=canvas.querySelector('.rs-pop');
          const match=pop?.textContent.match(/^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d/);
          if(match&&!pop.hidden)setClock(indexOf(match[0]),p);
        }
      });
    }

    function timeTable(p,config) {
      const root=p.body;
      let object=p.type==='object',cat=config.kind,id=config.id,v=config.var;
      let order=[],elapsed=false,page=0,limit=100,serial=0;
      const q=s=>root.querySelector(s);
      const label=(name,body)=>'<label>'+esc(name)+body+'</label>';
      const options=()=>object?m.vars[cat].map((z,i)=>[i,z[lang]+' ('+z.unit+')']):m.ids[cat].map(k=>[k,k]);
      const headers=()=>order.map(key=>object?m.vars[cat][key][lang]+' ('+m.vars[cat][key].unit+')':key+' ('+m.vars[cat][v].unit+')');
      function reset(){
        const keys=options().map(([k])=>k),primary=object?v:id;
        order=[primary,...keys.filter(k=>k!==primary)].slice(0,object?Math.min(4,keys.length):Math.min(3,keys.length));
      }
      function draftTable(){
        const limitCols=object?Infinity:Math.max(6,Math.min(256,Math.floor(2400000/m.n)));
        window.Flow7Figures.selection({owner:root,m,inp,mode:p.type,title:names[p.type],
          model:{kind:cat,id,var:v,order,begin:p.begin,end:p.end,elapsed},
          canElapsed:Number.isFinite(start),active:()=>!p.removed&&!stale()&&root===p.body,
          content({x,root:box,controls,choose,vars,button}){
            let search='';
            const columns=()=>object?vars(x.kind):m.ids[x.kind].map(k=>[k,k]);
            const mount=()=>{
              box.innerHTML='<div class="fg72grid">'+controls(x,{hideId:!object,hideVar:object})+'</div>'+
                '<div class="fg72row"><b></b><input type="search" placeholder="'+t('筛选可选列','Filter available columns')+'">'+
                (!object?button('map',t('地图加列','Add from map')):'')+'</div>'+
                '<div class="fg72columns"><div></div><div></div></div><div class="fg72status" role="status"></div>';
              choose(x,box.querySelector('.fg72grid'),k=>{
                if(k==='kind'){
                  const init=pick({kind:x.kind});x.id=init.id;x.var=init.var;
                  const key=object?x.var:x.id;
                  x.order=[key,...columns().map(([k])=>k).filter(k=>k!==key)].slice(0,object?4:3);
                  search='';
                }
                mount();
              });
              const [available,chosen]=box.querySelector('.fg72columns').children;
              const items=new Map(columns()),input=box.querySelector('input[type=search]');
              const tell=text=>box.querySelector('.fg72status').textContent=text;
              const refresh=()=>{
                const active=new Set(x.order),top=chosen.scrollTop;
                box.querySelector('.fg72row b').textContent=t('已选列','Selected')+' · '+x.order.length+' / '+Math.min(items.size,limitCols);
                chosen.innerHTML=x.order.map((k,i)=>'<div data-index="'+i+'"><span>'+esc(items.get(k))+'</span>'+
                  button('up','↑',!i)+button('down','↓',i===x.order.length-1)+button('drop','−',x.order.length===1)+'</div>').join('');
                chosen.scrollTop=top;
                available.innerHTML='';
                const fragment=document.createDocumentFragment();
                let matches=0;
                for(const [key,title] of items){
                  if(active.has(key)||!title.toLowerCase().includes(search.toLowerCase()))continue;
                  if(++matches>200)continue;
                  const b=document.createElement('button');b.type='button';b.textContent='＋ '+title;
                  b.disabled=x.order.length>=limitCols;b.onclick=()=>add(key);fragment.append(b);
                }
                available.append(fragment);
                tell(matches>200?t('显示前 200 项，请输入编号筛选。','Showing the first 200 matches. Filter by ID.'):
                  matches?t('左侧加入，右侧调整顺序。','Add on the left. Reorder on the right.'):t('没有其他匹配项。','No more matching columns.'));
              };
              const add=k=>{
                if(x.order.includes(k))return tell(t('这一列已选。','Column already selected.'));
                if(x.order.length>=limitCols)return tell(t('已达到列数上限。','Column limit reached.'));
                x.order.push(k);search='';input.value='';refresh();chosen.scrollTop=chosen.scrollHeight;
              };
              if(!object)box.querySelector('[data-do=map]').onclick=()=>{
                window.Flow7Figures.pickObject({inp,kind:x.kind,list:m.ids[x.kind],append:true,current:m.ids[x.kind].find(k=>!x.order.includes(k)),apply:add});
              };
              input.value=search;input.oninput=()=>{search=input.value.trim();refresh()};
              chosen.onclick=e=>{
                const row=e.target.closest('[data-index]'),k=e.target.dataset.do;if(!row||!k)return;
                const i=+row.dataset.index;
                if(k==='drop'&&x.order.length>1)x.order.splice(i,1);
                else if(k==='up'||k==='down'){
                  const j=i+(k==='up'?-1:1);if(j<0||j>=x.order.length)return;
                  [x.order[i],x.order[j]]=[x.order[j],x.order[i]];
                }else return;
                refresh();
              };
              refresh();
            };
            mount();
            return ()=>{if(!x.order.length||new Set(x.order).size!==x.order.length||x.order.length>limitCols)
              throw Error(t('请检查已选列。','Check selected columns.'))};
          },
          commit(x){
            cat=x.kind;id=object?x.id:x.order[0];v=object?x.order[0]:x.var;
            order=x.order.slice();elapsed=x.elapsed;p.begin=x.begin;p.end=x.end;page=0;
            drawSide();refresh();
          }
        });
      }
      function drawSide() {
        const side=q('.rs-side'),candidates=options(),max=object?candidates.length:Math.max(6,Math.min(256,Math.floor(2400000/m.n)));
        const sideTop=side.scrollTop;
        side.innerHTML=(window.Flow7Figures?.selection?btn('draft',t('整窗设置…','Edit selection…'),undefined,'rs-wide fg72launch'):'')+
          label(t('类别','Category'),'<select data-key="cat">'+opts(available.filter(k=>object||k!=='sys').map(k=>[k,kinds[k]]),cat)+'</select>')+
          (object&&cat!=='sys'?label(t('对象','Object'),'<select data-key="id">'+opts(m.ids[cat].map(k=>[k,k]),id)+'</select>'):'')+
          (!object?label(t('变量','Variable'),'<select data-key="var">'+opts(m.vars[cat].map((a,i)=>[i,a[lang]+' ('+a.unit+')']),v)+'</select>'):'')+
          '<p class="rs-note">'+t('在下方增减列，箭头调整次序。','Select columns. Use arrows to reorder.')+(object?'':t('此模型上限 '+max+' 个对象。',' Up to '+max+' objects for this model.'))+'</p>'+
          '<div class="fp7checklist">'+[...order,...candidates.map(([key])=>key).filter(k=>!order.includes(k))].map(k=>{
            const i=order.indexOf(k);
            const name=object?m.vars[cat][k][lang]+' ('+m.vars[cat][k].unit+')':k;
            return '<div><label><input type="checkbox" data-col="'+esc(k)+'" '+(i<0?'':'checked')+' '+(i<0&&order.length>=max||i>=0&&order.length===1?'disabled':'')+'>'+esc(name)+'</label>'+
              (i>=0?'<button data-move="-1" data-n="'+i+'" title="'+t('前移','Earlier')+'" '+(i===0?'disabled':'')+'>↑</button><button data-move="1" data-n="'+i+'" title="'+t('后移','Later')+'" '+(i+1===order.length?'disabled':'')+'>↓</button>':'')+'</div>';
          }).join('')+'</div>'+
          label(t('开始','From'),'<input type="datetime-local" step="1" data-key="start" value="'+stamp(p.begin).replace(' ','T')+'">')+
          label(t('结束','To'),'<input type="datetime-local" step="1" data-key="end" value="'+stamp(p.end).replace(' ','T')+'">')+
          '<label class="fp7elapsed"><input type="checkbox" data-key="elapsed" '+(elapsed?'checked':'')+(!Number.isFinite(start)?' disabled':'')+'>'+t('从模拟开始算起 (h)','Elapsed since start (h)')+'</label>'+
          '<div class="fp7group">'+btn('range',t('应用','Apply'))+btn('reset',t('全时段','Full run'))+'</div><div class="fp7msg" role="alert"></div>';
        if(cat!=='sys'&&window.Flow7Figures?.pickObject&&inp){
          const select=q('[data-key=id]'),current=object?select.value:candidates.find(([key])=>!order.includes(key))?.[0];
          const picker=document.createElement('button');picker.type='button';picker.className='rs-pick-map7';
          picker.textContent=object?t('从地图选取','Pick on map'):t('从地图加一列','Add from map');
          picker.disabled=!object&&(order.length>=max||!current);
          (select||q('[data-key=var]')).closest('label').after(picker);
          picker.onclick=()=>window.Flow7Figures.pickObject({inp,kind:cat,list:m.ids[cat],current,append:!object,apply:label=>{
            if(!picker.isConnected||stale())return;
            if(object){select.value=label;select.dispatchEvent(new Event('change',{bubbles:true}));}
            else if(!order.includes(label)&&order.length<max){order.push(label);drawSide();refresh()}
            else q('.fp7msg').textContent=t('该对象已在表中。','Already in the table.');
          }});
        }
        side.scrollTop=sideTop;
      }
      function apply(){
        const begin=clamp(Math.ceil(indexOf(q('[data-key=start]').value)),0,m.n);
        const end=clamp(Math.floor(indexOf(q('[data-key=end]').value)),-1,m.n-1);
        if(!(begin<=end)){q('.fp7msg').textContent=t('时段内没有保存点。','No saved times in range.');return;}
        p.begin=begin;p.end=end;drawSide();refresh();
      }
      async function refresh(){
        const task=++serial;
        p.jump=null;
        p.config={kind:cat,id,var:v};
        const main=q('.rs-main');
        main.textContent=t('正在读取保存点…','Reading saved points…');
        try{
          const count=p.end-p.begin+1,arrays=[];
          for(const col of order){
            const a=await invoke('series',{kind:cat,id:object?id:col,var:object?col:v});
            if(task!==serial||p.removed)return;
            if(!Array.isArray(a)||a.length!==m.n)throw Error(t('结果时刻不符。','Saved time count changed.'));
            arrays.push(a);
          }
          const h=[elapsed?t('历时 (h)','Elapsed (h)'):t('保存时刻','Time'),...headers()];
          const head=object?(cat==='sys'?kinds.sys:id):m.vars[cat][v][lang];
          const stampOf=i=>elapsed?(base+dt*i-start)/3600000:stamp(i);
          const vIndex=v,row=i=>[stampOf(i),...arrays.map(a=>a[i])];
          main.innerHTML='<div class="fp7tabletop"><strong>'+esc(head)+'</strong><small>'+count+t(' 个时刻',' periods')+'</small>'+btn('csv','CSV')+'</div>'+
            '<div class="rs-scr"><table><thead><tr>'+h.map(k=>'<th>'+esc(k)+'</th>').join('')+'</tr></thead><tbody></tbody></table></div>'+
            '<div class="fp7pager">'+btn('prev','‹',t('上一页','Previous page'))+'<span></span>'+btn('next','›',t('下一页','Next page'))+'</div>';
          window.Flow7Figures?.attach(q('.fp7tabletop'),main,()=>{
            if(count*order.length>2400000)throw Error(t('请先缩短此表的时段。','Shorten the table time window.'));
            return [[h[0]+(elapsed?' · '+date(start):''),...h.slice(1).map(x=>head+' · '+x)],...Array.from({length:count},(_,j)=>row(p.begin+j))];
          },head,invoke);
          const pages=Math.ceil(count/limit);
          function draw() {
            page=clamp(page,0,pages-1);
            const begin=p.begin+page*limit;
            q('tbody').innerHTML=Array.from({length:Math.min(limit,p.end-begin+1)},(_,j)=>{
              const i=begin+j;
              return '<tr data-at="'+i+'" class="'+(p.i===i?'fp7picked':'')+'">'+row(i).map((v,k)=>{
                const n=k?window.Pro7?.digits?.(cat,object?+order[k-1]:+vIndex):null;
                const val=typeof v==='string'?esc(v):Number.isFinite(v)&&Number.isInteger(n)&&n>=0&&n<=12?v.toFixed(n):show(v);
                return k?'<td>'+val+'</td>':'<td><button>'+val+'</button></td>';
              }).join('')+'</tr>';
            }).join('');
            q('.fp7pager span').textContent=(page+1)+' / '+pages;
            q('.fp7pager [data-p7=prev]').disabled=page===0;
            q('.fp7pager [data-p7=next]').disabled=page===pages-1;
            q('.rs-scr').scrollTop=0;
          }
          q('.fp7pager [data-p7=prev]').onclick=()=>{page--;draw();};
          q('.fp7pager [data-p7=next]').onclick=()=>{page++;draw();};
          q('tbody').onclick=e=>{const tr=e.target.closest('[data-at]');if(tr)setClock(+tr.dataset.at,p);};
          q('[data-p7=csv]').onclick=async()=>{
            try{
              const columns=[h[0]+(elapsed?' · '+date(start):''),...h.slice(1).map(v=>head+' · '+v)];
              const lines=[columns.map(cell).join(',')];let length=0;
              for(let i=p.begin;i<=p.end;i++){
                const line=row(i).map(cell).join(',');
                length+=line.length+2;
                if(length>32*1024*1024)throw Error(t('请缩短导出时段。','Use a shorter export window.'));
                lines.push(line);
              }
              await invoke('saveText',{name:'Flowline-'+p.type+'-'+p.num+'.csv',ext:'csv',text:lines.join('\r\n')});
            }catch(e){err(e);}
          };
          draw();
          p.jump=i=>{
            const inside=i>=p.begin&&i<=p.end;
            p.readout.textContent=inside?stamp(i):t('所选时段外','Outside window');
            if(inside&&Math.floor((i-p.begin)/limit)!==page){page=Math.floor((i-p.begin)/limit);draw();}
            q('.fp7picked')?.classList.remove('fp7picked');
            const tr=q('[data-at="'+i+'"]');
            if(!tr)return;
            tr.classList.add('fp7picked');
            const sc=q('.rs-scr'),b=sc.getBoundingClientRect(),r=tr.getBoundingClientRect();
            if(r.top<b.top+35||r.bottom>b.bottom)sc.scrollTop+=r.top-b.top-b.height/2;
          };
          p.jump(p.i);
        }catch(e){if(!p.removed&&task===serial)main.textContent=e.message;}
      }
      root.innerHTML='<div class="rs-view fp7table"><div class="rs-body"><div class="rs-side"></div><div class="rs-main"></div></div></div>';
      reset();drawSide();refresh();
      q('.rs-side').onchange=e=>{
        const k=e.target.dataset.key;
        if(k==='start'||k==='end')return;
        if(k==='cat'){
          const a=pick({kind:e.target.value});cat=a.kind;id=a.id;v=a.var;reset();
        }else if(k==='id')id=e.target.value;
        else if(k==='var')v=+e.target.value;
        else if(k==='elapsed')elapsed=e.target.checked;
        else if(e.target.hasAttribute('data-col')){
          const col=object?+e.target.dataset.col:e.target.dataset.col;
          if(e.target.checked)order.push(col);else order=order.filter(x=>x!==col);
        }
        drawSide();refresh();
      };
      q('.rs-side').onclick=e=>{
        const k=e.target.dataset.p7;
        if(k==='draft')return draftTable();
        if(k==='range')return apply();
        if(k==='reset'){p.begin=0;p.end=m.n-1;}
        else if(e.target.dataset.move){
          const i=+e.target.dataset.n,j=i+ +e.target.dataset.move;
          if(j<0||j>=order.length)return;
          [order[i],order[j]]=[order[j],order[i]];
        }else return;
        drawSide();refresh();
      };
    }
    function changeType(p,type,config){
      if(p.type!==type){
        p.label='';p.routeName='';p.inpProfile='';
        p.box.querySelector('.fp7profiles input').value='';updateProfiles();
      }
      p.type=type;p.config=pick(config,type==='variable');
      if(type==='profile')updateProfiles();
      p.box.dataset.type=type;
      p.box.querySelector('.fp7choose').value=type;
      p.box.querySelector('.fp7profiles').hidden=type!=='profile';
      p.box.querySelector('.fp7timeline').hidden=type!=='line'||!Number.isFinite(start);
      p.box.querySelector('.fp7series').hidden=!['line','scatter','freq'].includes(type);
      p.box.querySelector('.fp7charttools').hidden=!['line','profile','scatter','freq'].includes(type);
      p.box.querySelector('.fp7detail').parentElement.hidden=type==='profile';
      p.box.querySelector('.fp7label').value=p.label;
      p.begin=0;p.end=m.n-1;p.readout.textContent='';
      if(byTime(p))timeTable(p,p.config);
      else embed(p,p.config);
      chrome();
    }
    function draggable(p,handle,resize=false){
      let gesture=null;
      handle.onpointerdown=e=>{
        if(e.button!==0||full||e.target.closest('button,select,input'))return;
        gesture={x:e.clientX,y:e.clientY,rect:p.rect,id:e.pointerId};
        handle.setPointerCapture(e.pointerId);
      };
      handle.onpointermove=e=>{
        if(!gesture||e.pointerId!==gesture.id)return;
        const {x,y,rect:r}=gesture;
        const dx=e.clientX-x,dy=e.clientY-y;
        const w=stage.clientWidth+stage.scrollLeft,h=stage.clientHeight+stage.scrollTop;
        if(!resize&&Math.abs(dx)+Math.abs(dy)<3)return;
        mode='manual';
        drawFrame(p,resize?{...r,w:clamp(r.w+dx,432,Math.max(432,w-r.x-4)),h:clamp(r.h+dy,216,Math.max(216,h-r.y-4))}:
          {...r,x:clamp(r.x+dx,0,w-75),y:clamp(r.y+dy,0,h-38)});
      };
      handle.onpointerup=handle.onpointercancel=()=>{gesture=null;chrome();};
    }
    function setHold(p,record){
      p.lock=record;
      if(!record){
        p.held?.remove();p.held=null;p.body.hidden=false;
        p.readout.textContent='';p.box.classList.remove('fp7haslock');
        chrome();refreshTime(p);return;
      }
      p.body.hidden=true;p.box.querySelector('.fp7tools').hidden=true;
      p.box.classList.remove('fp7setup');p.box.classList.add('fp7haslock');
      p.held=document.createElement('div');p.held.className='fp7held';
      const notice=t('已锁图 · 静态保留 · ','Locked snapshot · ')+record.desc;
      const read=()=>record.rows;
      p.held.innerHTML='<div><strong>'+esc(notice)+'</strong></div>';
      p.held.append(record.svg.cloneNode(true));
      p.body.after(p.held);
      window.Flow7Figures?.attach(p.held.firstChild,p.held,read,notice,invoke);
      p.readout.textContent=t('不联动时刻。解除后按当前运行重画。','Unlinked from time. Unlock to redraw the current run.');
      chrome();
    }
    function hold(p){
       if(p.lock){
         const id=locks.indexOf(p.lock);if(id>=0)locks.splice(id,1);
         setHold(p,null);return;
       }
       try{
         const parent=p.body.querySelector('.rs-main');
         const chart=parent?.querySelector('.rs-chart svg');
         if(!chart?.fg7)throw Error(t('等候图形就绪。','Wait for the graph to load.'));
         if(locks.length>=4)throw Error(t('最多同时锁定 4 张图。','Up to 4 locked charts.'));
         const action=parent.querySelector('.fgprint7')?.fg7;
         if(!action)return;
         const rows=action.rows();
         if(rows.length>100001||JSON.stringify(rows).length>8*1024**2)throw Error(t('数据过多，请缩短所选时段后锁图。','Select a shorter time window before locking.'));
         // Only a chart and its displayed columns are retained. No source path, workspace or run object is read back.
         const svg=window.Flow7Figures.cloneChart(chart,t('锁定快照 · ','Locked snapshot · ')+action.title);
         if(svg.outerHTML.length>8*1024**2)throw Error(t('图形过大，请缩短时段。','Select a shorter period for the chart.'));
         const rec={type:p.type,config:picks(p)[0]||p.config,rows,svg,desc:action.title};
         locks.push(rec);setHold(p,rec);hint(t('点「收起」后可重算。锁图保留至解除、关闭或切换工程。','Keep the workspace before rerunning. Locks end on unlock, close or project switch.'));
       }catch(e){err(e)}
    }
    function remove(p,all=false) {
      if(!all&&p.lock){const i=locks.indexOf(p.lock);if(i>=0)locks.splice(i,1)}
      p.removed=true;p.watch?.disconnect();p.instance?.destroy();p.series.clear();p.box.remove();p.tab.remove();
      panels=panels.filter(q=>q!==p);
      if(full===p)full=null;
      if(focused===p)focused=panels.at(-1)||null;
      if(!all){if(mode==='manual')chrome();else place(mode);}
    }
    function add(type,selected) {
      if(panels.length>=6||!Object.hasOwn(names,type))return;
      const focusPick=selected||focused&&picks(focused)[0]||focused?.config||initial;
      if(full)maximize(full);
      const p={num:++serial,box:document.createElement('article'),tab:document.createElement('button'),
        label:'',series:new Map(),i:clock,fixed:false,grid:true,bold:false,color:'#087e78',removed:false};
      p.box.className='fp7panel';
      p.box.innerHTML='<div class="fp7handle"><span>'+p.num+'</span><b></b>'+
        btn('hold',t('锁图','Lock'))+btn('pin',t('联动','Linked'))+btn('edit',t('设置','Setup'))+btn('max','□',t('最大化','Maximize'))+btn('close','×',t('关闭窗口','Close view'))+'</div>'+
        '<div class="fp7tools" hidden><div><label>'+t('内容','View')+'<select class="fp7choose">'+opts(Object.entries(names),type)+'</select></label>'+
        '<label>'+t('标题','Title')+'<input maxlength="45" class="fp7label fp7name" placeholder="'+t('自定义窗口名','View name')+'"></label></div>'+
        '<div class="fp7charttools"><label><input type="checkbox" class="fp7grid" checked>'+t('网格','Grid')+'</label><label><input class="fp7thick" type="checkbox">'+t('粗线','Bold line')+'</label>'+
        '<label><input class="fp7detail" type="checkbox">'+t('显示摘要','Summary')+'</label>'+
        '<label class="fp7series">'+t('首序列','Series 1')+'<input class="fp7color" type="color" value="#087e78"></label>'+
        '<label class="fp7timeline"><input class="fp7elap" type="checkbox">'+t('历时 (h)','Elapsed (h)')+'</label></div>'+
        '<div class="fp7profiles" hidden><select class="fp7routes"></select><input maxlength="32" placeholder="'+t('命名剖面','Route name')+'">'+btn('store',t('存入或更名','Save / rename'))+btn('forget',t('移除名称','Detach'))+btn('inp',t('写入 INP','Write INP'))+'</div></div>'+
        '<div class="fp7body"></div><div class="fp7read"></div><div class="fp7resize"></div>';
      p.body=p.box.querySelector('.fp7body');p.title=p.box.querySelector('.fp7handle b');p.readout=p.box.querySelector('.fp7read');
      p.action=k=>p.box.querySelector('.fp7handle [data-p7="'+k+'"]');
      panels.push(p);tabs.append(p.tab);stage.append(p.box);
      p.box.addEventListener('pointerdown',()=>{if(focused!==p)focus(p);},true);
      p.tab.onclick=()=>{focus(p);p.box.scrollIntoView({block:'nearest',inline:'nearest'});};
      p.action('hold').onclick=()=>hold(p);
      p.action('close').onclick=()=>remove(p);
      p.action('max').onclick=()=>maximize(p);
      p.box.querySelector('.fp7handle').ondblclick=e=>{if(!e.target.closest('button,input,select'))maximize(p);};
      p.action('pin').onclick=()=>{p.fixed=!p.fixed;chrome();if(!p.fixed&&$('#fp7link').checked){p.i=clock;refreshTime(p);}};
      p.action('edit').onclick=()=>{
        const bar=p.box.querySelector('.fp7tools'),on=bar.hidden;
        bar.hidden=!on;p.box.classList.toggle('fp7setup',on);
        p.action('edit').setAttribute('aria-pressed',String(on));
      };
      p.box.querySelector('.fp7name').oninput=e=>{p.label=e.target.value.trim();chrome();};
      p.box.querySelector('.fp7elap').onchange=e=>{p.elapsed=e.target.checked;adjust(p);};
      routeUI(p,p.box.querySelector('.fp7tools'));
      p.box.querySelector('.fp7grid').onchange=e=>{p.grid=e.target.checked;p.instance?.style?.(s=>s.axes[1].grid=p.grid);adjust(p);};
      p.box.querySelector('.fp7color').onchange=e=>{p.color=e.target.value;p.instance?.style?.(s=>s.lines[0].color=s.lines[0].markerColor=s.lines[0].fillColor=p.color);adjust(p);};
      p.box.querySelector('.fp7thick').onchange=e=>{p.bold=e.target.checked;p.instance?.style?.(s=>s.lines.forEach(x=>{x.width=p.bold?3.5:2.2;x.radius=p.bold?4.3:3}));adjust(p);};
      p.box.querySelector('.fp7detail').onchange=e=>p.box.classList.toggle('fp7summary',e.target.checked);
      p.box.querySelector('.fp7choose').onchange=e=>{
        const next=e.target.value,config=picks(p)[0]||p.config;
        p.watch?.disconnect();p.instance?.destroy();p.watch=p.jump=p.instance=null;
        p.series.clear();
        // Release the old view's delegated event listeners with its root.
        const node=document.createElement('div');node.className='fp7body';
        p.body.replaceWith(node);p.body=node;
        changeType(p,next,config);
      };
      draggable(p,p.box.querySelector('.fp7handle'));draggable(p,p.box.querySelector('.fp7resize'),true);
      place(mode==='manual'?'cascade':mode);
      focus(p);changeType(p,type,focusPick);
      return p;
    }
    const release=()=>{for(const p of [...panels])remove(p,true);full=focused=null;chrome();};
    async function sheet(){
      const title=t('结果图表快照','Saved result views');
      const boundary=t('图表对应各窗口当前状态。表格为当前页，报告保留当前展示内容。完整数值见各窗 CSV 或 RPT。','Each view uses its own settings. Tables show the current page. For full results, use CSV or RPT from each view.');
      const blocks=[];
      for(const p of panels){
        if(p.lock){
          const v=p.lock.svg.cloneNode(true);v.removeAttribute('width');v.removeAttribute('height');
          blocks.push('<article><h2>'+esc(t('锁定快照 · ','Locked snapshot · ')+p.lock.desc)+'</h2>'+v.outerHTML+'</article>');
          continue;
        }
        const body=p.body.querySelector('.rs-main');
        const msg=body.querySelector('.rs-msg');
        if(msg||!body.querySelector('.rs-content,.rs-scr'))throw Error(t('窗口内容尚未就绪，请先检查 ','Check this view before export: ')+p.num);
        const clone=body.cloneNode(true);
        const svg=clone.querySelector('.rs-chart svg');
        if(svg){
          const fresh=body.querySelector('.rs-chart svg'),use=window.Flow7Figures&&fresh?.fg7?window.Flow7Figures.cloneChart(fresh):svg;
          if(use!==svg)clone.querySelector('[data-fg-legend]>.rs-row')?.remove();
          use.removeAttribute('width');use.removeAttribute('height');
          svg.querySelector('.rs-cross')?.remove();
          const holder=clone.querySelector('.rs-chart');
          holder.replaceChildren(use);
        }
        clone.querySelectorAll('button,input,select,.rs-export,.rs-spacer,.rs-pop,.rs-pages,.fp7pager,.rs-extra').forEach(n=>{
          if(n.closest('td')&&n.nodeName==='BUTTON')n.replaceWith(document.createTextNode(n.textContent));
          else n.remove();
        });
        const legend=[...clone.querySelectorAll('.rs-key')];
        legend.forEach(e=>{const dot=e.querySelector('.rs-dot');if(dot){dot.textContent='● ';dot.style.color=dot.style.background;dot.style.background='none';}});
        if(!p.box.classList.contains('fp7summary'))clone.querySelector('.rs-cards')?.remove();
        let notes=[];
        if(byTime(p))notes.push(stamp(p.begin)+' – '+stamp(p.end)+' · '+body.querySelector('.fp7pager span')?.textContent);
        if(p.type==='event'){
          notes.push(t('阈值 > ','Threshold > ')+body.querySelector('.rs-limit')?.defaultValue+' · '+
            t('合并间隔 ≤ ','Merge gap ≤ ')+body.querySelector('.rs-gap')?.defaultValue+' min');
        }
        if(p.type==='profile')notes.push(p.body.querySelector('.rs-profile')?.textContent||'');
        if(body.querySelector('.rs-pages'))notes.push(body.querySelector('.rs-pages')?.innerText||'');
        const labels=notes.map(v=>'<p>'+esc(v)+'</p>').join('');
        const name=(p.label?p.label+' · ':'')+names[p.type];
        blocks.push('<article><h2>'+p.num+' · '+esc(name)+'</h2>'+labels+clone.innerHTML+'</article>');
      }
      const style='@page{size:A4 landscape;margin:14mm}body{max-width:1130px;margin:auto;padding:18px;font:14px/1.5 Segoe UI,Microsoft YaHei UI,sans-serif;color:#16394c}h2{font-size:17px;border-top:2px solid #087e78;padding-top:10px;color:#076c65}article+article{break-before:page}svg{width:100%;max-height:125mm;display:block;break-inside:avoid}.rs-row,.rs-cards{display:flex;flex-wrap:wrap;gap:10px}.rs-title,.rs-card{font-weight:600}.rs-card b{padding-left:6px}.rs-note,small,p{font-size:12px}.rs-bar{display:flex;gap:12px}.rs-bar div{display:none}table{width:100%;font-size:11px;overflow-wrap:anywhere;border-collapse:collapse}th,td{padding:4px;border-bottom:1px solid #dce6ea;text-align:right}thead{display:table-header-group}tr{break-inside:avoid}.fp7picked{background:#daf2eb;font-weight:bold}pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:11px}';
      const text='<!doctype html><html lang="'+(lang==='en'?'en':'zh')+'"><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'"><title>'+title+'</title><style>'+style+'</style><body><h1>Flowline · '+title+'</h1><p>'+esc(boundary)+'</p>'+blocks.join('')+'</body></html>';
      if(text.length>32*1024*1024)throw Error(t('快照过大，请减少窗口或缩短时段。','Reduce the number of windows or shorten the time range.'));
      if(await invoke('saveText',{name:'Flowline-Plots.html',ext:'html',text}))hint(t('已保存图表快照。','Saved the snapshot.'));
    }
    dlg.addEventListener('keydown',e=>{if(e.key!=='F1')e.stopPropagation();});
    let parked=false;
    function dispose(){
       if(disposed)return;
       disposed=true;if(desk?.m===m&&desk.dialog===dlg)desk=null;
       observer?.disconnect();release();dlg.onclose=null;if(dlg.open)dlg.close();dlg.remove();
    }
    function setup(p,key){
       if(!p)return;
       if(key==='routes'){p.box.querySelector('.fp7routes')?.focus();return;}
       if(p.lock){if(key==='preview')p.held.querySelector('.fgprint7').click();return}
       const pick=key==='preview'?'.fgprint7':'.rs-appearance7';
       const ready=()=>{
         if(disposed||p.removed||!dlg.open||different())return true;
         const button=p.body.querySelector(pick);
         if(button){button.click();return true}
         if(p.body.querySelector('.rs-msg')&&!/Reading|正在读取/.test(p.body.querySelector('.rs-msg').textContent))return true;
         return false;
       };
       if(p.body.querySelector(pick)){
         requestAnimationFrame(()=>requestAnimationFrame(ready));
       }else if(!ready()){
         const watch=new MutationObserver(()=>{if(ready())watch.disconnect()});
         watch.observe(p.body,{childList:true,subtree:true});
       }
    }
    function launch(key){
       if(key==='close'){locks.length=0;dispose();return true}
       if(parked){parked=false;document.body.append(dlg);dlg.showModal();observer?.observe(stage);for(const p of panels)adjust(p);}
       if(['tile','rows','columns','cascade'].includes(key)&&panels.length){place(key);return true}
       if(!key&&panels.length)return true;
       if(['preview','customize','profileStyle','routes'].includes(key)){
         const prof=key==='profileStyle'||key==='routes';
         let p=focused;
         if(!p||(key!=='preview'&&p.lock)||(prof&&p.type!=='profile')||(key==='customize'&&!['line','profile','scatter','freq'].includes(p.type)))
           p=panels.find(r=>!r.lock&&r.type===(prof?'profile':'line'))||add(prof?'profile':'line',pick(initial));
         if(!p){hint(t('请先关闭一个窗口。','Close another view first.'));return true;}
         focus(p);if(full!==p)maximize(p);
         if(p.box.querySelector('.fp7tools').hidden)p.action('edit').click();
         setup(p,key);
       }else if(Object.hasOwn(names,key)){
         const p=add(key,pick(initial,key==='variable'));
         if(p)p.action('edit').click();else hint(t('请先关闭一个窗口。','Close another view first.'));
       }else{
         add('line',pick(initial));add(names.variable?'variable':'object',pick(initial,true)||pick(initial));
         if(key==='cascade')place('cascade');
       }
       return true;
    }
    desk={m,lang,staticMode,dialog:dlg,root:()=>focused?.held||focused?.body,dispose,launch};
    dlg.onclose=()=>{if(!parked&&!dlg.open){if(!staticMode)locks.length=0;dispose()}};
    top('park').onclick=()=>{parked=true;observer?.disconnect();dlg.close();dlg.remove()};

    top('exit').onclick=()=>dlg.close();top('all').onclick=()=>{if(!staticMode)locks.length=0;release()};top('sheet').onclick=()=>sheet().catch(err);
    top('add').onclick=()=>{const p=add($('#fp7type').value);if(p){p.box.scrollIntoView({block:'nearest'});p.action('edit').click();}};
    for(const k of ['tile','rows','columns','cascade'])top(k).onclick=()=>place(k);
    top('prev').onclick=()=>setClock(clock-1);top('next').onclick=()=>setClock(clock+1);
    $('#fp7time').oninput=e=>{$('#fp7stamp').textContent=stamp(+e.target.value);};
    $('#fp7time').onchange=e=>setClock(+e.target.value);
    $('#fp7index').onchange=e=>{if(!valid(+e.target.value-1))updateTop();else setClock(+e.target.value-1);};
    $('#fp7link').onchange=()=>{chrome();if($('#fp7link').checked)setClock(clock);};
    dlg.showModal();updateTop();guide();
    launch(request);
    if(!staticMode&&locks.length){
       const current=focused;
       for(const record of locks){
         const p=add(record.type,pick(record.config));
         if(p)setHold(p,record);
       }
       if(current){
         if(!current.box.querySelector('.fp7tools').hidden)current.action('edit').click();
         focus(current);
       }
    }
    observer=new ResizeObserver(()=>{
      if(stale())return;
      if(full)drawFrame(full,{x:7,y:7,w:stage.clientWidth-14,h:stage.clientHeight-14});
      else if(mode!=='manual')place(mode);
    });
    observer.observe(stage);
    return true;
  }
  if(typeof window!=='undefined')window.Flow7Plots=Object.freeze({open,archive,restore,copyTarget,clearDraft});
  if(typeof module==='object'&&module.exports)module.exports={shape,startClock,cell,readProfiles,profileChange};
})();

