/* Flowline · saved-period event studies and calibration. No solver or network.
 * Index 0 is the first stored date. All clock arithmetic uses UTC only as a
 * representation of wall-clock values. Never insert an invented t=0 sample.
 */
;(() => {
  'use strict';
  const finite = Number.isFinite;
  const h = text => String(text ?? '').replace(/[&<>"']/g, ch =>
    ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
  const fmt = (x,n=6) => finite(x) ? String(+x.toPrecision(n)) : '—';
  const at = ms => new Date(ms).toISOString().slice(0,19).replace('T',' ');
  const key = (kind,id,v) => JSON.stringify([kind,id,v]);
  const cap = (v,a,b) => Math.max(a, Math.min(v,b));
  const cell = v => {
    if (typeof v === 'number') return finite(v) ? String(v) : '';
    let s=String(v ?? '');
    if (/^\s*[-=+@\t\r]/.test(s)) s="'"+s;
    return '"'+s.replaceAll('"','""')+'"';
  };
  const csv = rows => rows.map(row=>row.map(cell).join(',')).join('\r\n');
  const need = (ok, code) => { if(!ok) throw Error(code); };
  const flowToL = {'ft³/s':28.316846592,'gal/min':3.785411784/60,MGD:3785411.784/86400,
    'm³/s':1000,'L/s':1,MLD:1000000/86400};
  const qualityStart = {sub:8,node:6,link:5};
  function measures(m,kind,v) {
    const item=m.vars[kind][v], unit=item.unit;
    // Derive units from both the native variable code and its unit. An
    // arbitrary concentration must never be integrated as if it were a flow.
    const quality=item.code>=qualityStart[kind] && ['mg/L','μg/L','count/L'].includes(unit);
    const link=kind==='link', flowIndex=quality ?
      m.vars[kind].findIndex(x=>x.code===(link?0:4)) : -1;
    const q=quality?m.vars[kind][flowIndex]?.unit:unit;
    const litres=flowToL[q], isUS=['CFS','GPM','MGD'].includes(m.flow);
    const depth=/^(mm|in)\/([hd])$/.exec(unit);
    const vol=litres ? (isUS?'ft³':'m³') : depth?depth[1]:null;
    const k=litres?litres/(isUS?28.316846592:1000):depth?1/(depth[2]==='d'?86400:3600):null;
    const mass=quality && litres ? (unit==='count/L'?'count':'g') : null;
    const loadFactor=mass?litres/(unit==='mg/L'?1000:unit==='μg/L'?1e6:1):null;
    return {unit,quality,flowIndex,vol,k,mass,loadFactor,absolute:link&&!!litres&&!quality};
  }
  function summary(values) {
    let n=0, mean=0, m2=0, m3=0, lo=null, hi=null;
    for (const x of values) {
      if(!finite(x))continue;
      const delta=x-mean, d=delta/++n, term=delta*d*(n-1);
      m3+=term*d*(n-2)-3*d*m2;
      m2+=term;mean+=d;
      if(lo===null||x<lo)lo=x;
      if(hi===null||x>hi)hi=x;
    }
    const sd=n>1?Math.sqrt(Math.max(0,m2)/(n-1)):null;
    const skew=n>2&&sd>0?n*m3/((n-1)*(n-2)*sd**3):null;
    return {n,mean:n?mean:null,sd,skew,lo,hi};
  }
  // Pick an event by the primary variable. Integrals count retained samples
  // only. A missing period splits independent events even at long separation.
  function events(a,q,d,c) {
    const {begin,end,epoch,step,period,threshold,minVolume,gap,absolute}=c;
    need(Number.isInteger(begin)&&Number.isInteger(end)&&begin>=0&&end<a.length&&end>=begin,'range');
    need(finite(epoch)&&finite(step)&&step>0,'range');
    need(!d.quality||!d.mass||q?.length===a.length,'flow');
    const independent=period==='event';
    const granularity={day:10,month:7,year:4}[period];
    need(independent||granularity,'period');
    const list=[];let group=null, count=0, lost=0, below=0, filtered=0, calendar='', seen=0;
    function finish() {
      if(!group)return;
      const e=group;group=null;
      if(!e.n)return;
      if(minVolume>0&&!(e.total>minVolume)){filtered++;return;}
      e.sum/=e.n;
      e.span=(e.last-e.first+1)*step/3600;e.active=e.n*step/3600;
      e.mid=(e.first+e.last)/2;
      e.interval=list.length?(e.mid-list.at(-1).mid)*step/3600:null;
      e.meanLoad=d.mass?e.load/(e.n*step):null;
      list.push(e);
    }
    for(let i=begin;i<=end;i++) {
      const raw=a[i], value=absolute?Math.abs(raw):raw;
      const flow=d.mass?Math.abs(q[i]):value;
      if(!finite(raw)||(d.mass&&!finite(q[i]))) {
        lost++;
        if(independent)finish();
        continue;
      }
      if(!independent){
        const k=at(epoch+i*step*1000).slice(0,granularity);
        if(k!==calendar){finish();calendar=k;seen++;}
      }
      if(threshold!==null&&value<=threshold){below++;continue;}
      if(independent&&group&&i>group.last+1&&(i-group.last-1)*step>=gap*3600)finish();
      if(!group)group={first:i,last:i,at:i,peak:value,n:0,sum:0,total:d.vol?0:null,
        load:d.mass?0:null,peakLoad:null,calendar};
      const e=group;
      e.n++;count++;e.last=i;e.sum+=value;
      if(value>e.peak){e.peak=value;e.at=i;}
      if(d.vol)e.total+=flow*step*d.k;
      if(d.mass) {
        const rate=flow*value*d.loadFactor;
        e.load+=rate*step;
        if(e.peakLoad===null||rate>e.peakLoad)e.peakLoad=rate;
      }
    }
    finish();
    return {list,lost,count,below,filtered,seen};
  }
  function rank(list,metric,c,lost) {
    const ordered=list.filter(e=>finite(e[metric])).sort((a,b)=>b[metric]-a[metric]||a.first-b.first);
    const exposure=(c.end-c.begin+1)*c.step/31557600;
    const recurrence=ordered.length>=2&&!lost&&exposure>=1;
    // Use the actual fraction >= x. Equal magnitudes share the same count.
    for(let i=0;i<ordered.length;) {
      let j=i+1;
      while(j<ordered.length&&ordered[j][metric]===ordered[i][metric])j++;
      for(let k=i;k<j;k++)Object.assign(ordered[k],{rank:i+1,exceed:100*j/ordered.length,
        years:recurrence?exposure/j:null});
      i=j;
    }
    return {ordered,recurrence,exposure,stats:summary(ordered.map(e=>e[metric]))};
  }
  function bins(values,n) {
    if(!values.length)return [];
    const {lo,hi}=summary(values);
    if(lo===hi)return [{lo,hi,count:values.length}];
    n=cap(Math.round(n)||Math.ceil(Math.sqrt(values.length)),1,40);
    const dx=(hi-lo)/n;
    const b=Array.from({length:n},(_,i)=>({lo:lo+i*dx,hi:i===n-1?hi:lo+(i+1)*dx,count:0}));
    for(const x of values) {
      let i=cap(Math.floor((x-lo)/dx),0,n-1);
      while(i>0&&x<b[i].lo)i--;
      while(i<n-1&&x>=b[i].hi)i++;
      b[i].count++;
    }
    return b;
  }
  function utcDay(token) {
    const f=/^(\d{1,2})\/(\d{1,2})\/(\d{4})$/.exec(token);
    if(!f)return NaN;
    const ms=Date.UTC(+f[3],f[1]-1,+f[2]),dt=new Date(ms);
    return dt.getUTCFullYear()===+f[3]&&dt.getUTCMonth()===f[1]-1&&dt.getUTCDate()===+f[2]?ms:NaN;
  }
  function clock(token){
    const f=/^(\d{1,2}):([0-5]\d)(?::([0-5]\d))?$/.exec(token);
    return f&&+f[1]<24?(+f[1]*3600+ +f[2]*60+ +(f[3]||0))*1000:NaN;
  }
  function startOf(inp) {
    const opts={};let section='';
    for(const raw of String(inp||'').split(/\r?\n/)) {
      const row=raw.split(';')[0].trim().toUpperCase();
      if(row[0]==='['){section=row;continue;}
      if(section!=='[OPTIONS]')continue;
      const [k,v]=row.split(/\s+/);
      if(k==='START_DATE'||k==='START_TIME')opts[k]=v;
    }
    return utcDay(opts.START_DATE)+clock(opts.START_TIME??'00:00');
  }
  // SWMM 5.1 calibration files contain one location per block. No guessing
  // of a flow unit, pollutant order, station, time zone or time tolerance.
  function bindingText(m,kind,v) {
    const variable=m.vars[kind][v];
    return encodeURIComponent(JSON.stringify([kind,variable.code,variable.en,variable.unit]));
  }
  function stationText(m,kind,v,field,begin,end) {
    const variable=m.vars[kind][v], origin=Date.parse(m.start+'Z');
    need(!/[;\s\x00-\x1f]/.test(field.id),'unsafeId');
    need(variable.code<qualityStart[kind]||!qualityStart[kind]||
      m.vars[kind].filter(x=>x.code>=qualityStart[kind]).length===1,'allPollutants');
    const out=['; Flowline station · '+kind+' · '+variable.en+' ('+variable.unit+')',
      '; FL7 '+bindingText(m,kind,v),field.synthetic?'; Synthetic teaching data':'; User-supplied observations',field.id];
    for(let i=begin;i<=end;i++){
      const ms=origin+1000*i*m.step,y=field.column.get(ms);
      if(!finite(y))continue;
      const stamp=at(ms);
      out.push(stamp.slice(5,7)+'/'+stamp.slice(8,10)+'/'+stamp.slice(0,4)+' '+stamp.slice(11,stamp.endsWith(':00')?16:19)+' '+String(y));
    }
    need(out.length>4,'noMatch');
    return out.join('\r\n')+'\r\n';
  }
  function calibration(text,m,kind,v,origin) {
    const ids=new Map(), stations=new Map(), base=Date.parse(m.start+'Z');
    for(const id of m.ids[kind]){
      const k=id.toUpperCase();
      need(!ids.has(k),'identity');ids.set(k,id);
    }
    const all=m.vars[kind].filter(t=>t.code>=qualityStart[kind]);
    const poll=all.findIndex(t=>t.code===m.vars[kind][v].code);
    const width=poll<0?1:all.length,col=poll<0?0:poll;
    need(typeof text==='string'&&text.length<=16*1024*1024,'size');
    need(!/[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufffd]/.test(text),'encoding');
    let station=null,line=0,total=0;
    function check(ok,msg){if(!ok)throw Object.assign(Error(msg),{line});}
    const synthetic=/^\s*;\s*(?:synthetic\b|教学数据|合成教学)/im.test(text);
    for(const tag of text.matchAll(/^\s*;\s*FL7[ \t]+(\S+)/gmi))need(tag[1]===bindingText(m,kind,v),'identity');
    for(const raw of text.replace(/^\ufeff/,'').split(/\r\n?|\n/)){
      line++;
      const row=raw.split(';')[0].trim();if(!row)continue;
      const fields=row.split(/\s+/);
      if(fields.length===1) {
        const id=ids.get(row.toUpperCase());
        check(id,'object');
        check(!station||station.stats.rows,'empty');
        check(!stations.has(id),'duplicate');
        station={id,synthetic,column:new Map(),stats:{matched:0,rows:0,outside:0,offGrid:0,missing:0,invalid:0,duplicates:0}};
        stations.set(id,station);continue;
      }
      check(station,'object');check(fields.length===2+width,'columns');
      check(++total<=500000,'size');
      const date=fields[0],elapsed=/^\d+$/.test(date);
      if(elapsed)check(finite(origin),'originTime');
      const day=elapsed?origin+86400000*Number(date):utcDay(date);
      const time=day+clock(fields[1]);
      check(Number.isSafeInteger(time)&&Math.abs(time)<=8640000000000000,'date');
      const vals=fields.slice(2).map(token=>{
        if(/^(?:NA|N\/A|NAN|--|NODATA)$/i.test(token))return null;
        check(/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[Ee][+-]?\d+)?$/.test(token)&&
          Math.abs(+token)<=1e35&&(+token!==0||!/[1-9]/.test(token.split(/[Ee]/)[0])),'value');
        return +token===-9999?null:+token;
      });
      const y=vals[col], s=station.stats;
      s.rows++;
      if(y===null){s.missing++;continue;}
      const i=(time-base)/(1000*m.step);
      if(i<0||i>m.n-1){s.outside++;continue;}
      if(!Number.isInteger(i)){s.offGrid++;continue;}
      if(station.column.has(time)){
        check(station.column.get(time)===y,'conflicts');s.duplicates++;continue;
      }
      station.column.set(time,y);s.matched++;
    }
    need(stations.size&&station.stats.rows,'empty');
    need([...stations.values()].some(x=>x.stats.matched),'noMatch');
    return [...stations.values()];
  }
  function paired(a,field,c) {
    const x=a.slice(c.begin,c.end+1);
    const y=x.map((_,i)=>field.column.get(c.epoch+(c.begin+i)*c.step*1000)??null);
    const z=globalThis.FieldCSV.compare(x,y,c.step);
    const sorted=[];let sumX=0,sumY=0;
    for(let i=0;i<x.length;i++)if(finite(x[i])&&finite(y[i])){
      sumX+=x[i];sumY+=y[i];sorted.push(x[i]-y[i]);
    }
    const residual=summary(sorted);
    return {...z,lag:z.peakCovered?z.lag:null,meanX:z.n?sumX/z.n:null,meanY:z.n?sumY/z.n:null,
      minError:residual.lo,maxError:residual.hi};
  }

  const teal='#087e78', orange='#c56529', ink='#193c51';
  const txt=(x,y,s,anchor='start',size=13,fill=ink,weight=400)=>
    '<text x="'+x+'" y="'+y+'" text-anchor="'+anchor+'" fill="'+fill+'" font-size="'+size+'" font-weight="'+weight+'">'+h(s)+'</text>';
  const box=(x,y,w,height,color,r=0)=>'<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+height+'" rx="'+r+'" fill="'+color+'"/>';
  const line=(x,y,a,b,stroke='#deeaee',dash='')=>'<path d="M'+x+' '+y+'L'+a+' '+b+'" fill="none" stroke="'+stroke+'" stroke-dasharray="'+dash+'"/>';
  const trunc=(s,n)=>String(s).length>n?String(s).slice(0,n-1)+'…':s;
  const nice=v=>Math.abs(v)<1e-12&&v===0?'0':fmt(v,4);
  const pt=(x,y,r,color)=>'<circle cx="'+x+'" cy="'+y+'" r="'+r+'" fill="'+color+'"/>';
  const path=(points,color,width=2)=>'<path d="'+points+'" stroke="'+color+'" fill="none" stroke-width="'+width+'" stroke-linejoin="round"/>';
  function domain(lo,hi,zero=false) {
    if(zero){lo=Math.min(0,lo);hi=Math.max(0,hi);}
    if(hi===lo){if(!hi)return [0,1];return [lo-Math.abs(lo)*.1,hi+Math.abs(hi)*.1];}
    return [lo,hi];
  }
  function tickText(x,lo,hi) {
    const range=hi-lo;
    if(x===0||Math.abs(x)<1e-12*Math.abs(range))return '0';
    const n=Math.max(4,Math.ceil(Math.log10(Math.abs(x)/range))+3);
    return fmt(x,Math.min(12,n));
  }
  function ranges(a,b,step,points){
    // At most a few points per screen column. Preserve finite runs and the
    // order of extrema. A gap can never turn into a connecting model line.
    const out=[];
    for(let i=a;i<=b;i+=step){
      let lo=-1,hi=-1,left=-1,right=-1;
      const flush=()=>{if(lo>=0)out.push(...new Set([left,Math.min(lo,hi),Math.max(lo,hi),right]));};
      for(let j=i;j<=b&&j<i+step;j++){
        const val=points[j];
        if(!finite(val)){flush();if(out.at(-1)!==null)out.push(null);lo=hi=left=right=-1;continue;}
        if(left<0)left=j;
        right=j;
        if(lo<0||val<points[lo])lo=j;
        if(hi<0||val>points[hi])hi=j;
      }
      flush();
    }
    return out;
  }
  // Pure SVG. The same view box and annotations are retained on export.
  function chart(c) {
    const {type,t,settings}=c, shape=type==='scatter', axisTime=['timeline','cal','residual'].includes(type);
    const W=830,H=324,L=100,R=802,T=64,B=250, wide=R-L, high=B-T;
    const color=settings.color;
    let content=box(0,0,W,H,'#fff'), marks='', graph='', lookup=()=>null;
    let x0=0,x1=1,y0=0,y1=1;
    let data=[],note=(c.zoom||c.bounds?t('局部范围 · ','Cropped range · '):'')+(c.foot||''), n=0,constant=null;
    const stamp=c.stamp;
    let a=c.begin,b=c.end;
    const dots=shape||type==='cal'||type==='residual';
    const bottom=c.xLabel;
    if(type==='hist') {
      data=c.buckets;n=data.length;
      x0=data[0].lo;x1=data.at(-1).hi;
      if(x0===x1){constant=x0;const pad=Math.abs(x0)*.1||1;x0-=pad;x1+=pad;}
      y1=Math.max(1,...data.map(d=>d.count));
    }else if(type==='freq'){
      x1=100;[y0,y1]=domain(c.stats.lo,c.stats.hi,true);
    }else if(shape||axisTime){
      let lower=null,upper=null;
      function adopt(v){if(!finite(v))return;
        if(lower===null||v<lower)lower=v;if(upper===null||v>upper)upper=v;}
      if(type==='residual')adopt(0);
      for(let i=a;i<=b;i++){
        const x=c.values[i], y=c.obs?.get(i);
        if(type==='cal'){adopt(x);adopt(y);}
        else if(shape&&finite(x)&&finite(y)){adopt(x);adopt(y);}
        else if(type==='residual'){if(finite(x)&&finite(y))adopt(x-y);}
        else if(!shape)adopt(x);
      }
      [y0,y1]=domain(lower??0,upper??1,!shape&&settings.zero);
      if(!shape&&finite(c.threshold)&&type==='timeline'){y0=Math.min(y0,c.threshold);y1=Math.max(y1,c.threshold);}
      x0=shape?y0:a;x1=shape?y1:b;
      if(x0===x1){x0-=.5;x1+=.5;}
    }
    if(c.bounds)[y0,y1]=c.bounds;
    if(c.zoom)[x0,x1,y0,y1]=c.zoom;
    const X=x=>L+wide*(x-x0)/(x1-x0), Y=y=>B-high*(y-y0)/(y1-y0);
    const ix=p=>x0+(p-L)*(x1-x0)/wide,iy=p=>y0+(B-p)*(y1-y0)/high;
    const labelX=x=>axisTime?(stamp(cap(Math.round(x),a,b)).slice(stamp(a).slice(0,10)===stamp(b).slice(0,10)?11:0,19)):tickText(x,x0,x1);
    const title=settings.title||c.title;
    content+=txt(18,23,trunc(title,/[\u3000-\u9fff]/.test(title)?27:44),'start',16,ink,650)+txt(810,22,trunc(c.legend,30),'end',12,color,600);
    content+=txt(18,45,trunc(c.subtitle,91),'start',12,'#546e80');
    const divs=axisTime?Math.max(1,Math.min(4,Math.round(x1-x0))):5;
    for(let j=0;j<=divs;j++){
      if(constant!==null||axisTime&&a===b)continue;
      let v=x0+(x1-x0)*j/divs;
      if(axisTime){v=Math.round(v);if(v<a||v>b||v<x0||v>x1)continue;}
      if(settings.grid&&j>0)graph+=line(X(v),T,X(v),B,'#edf2f1');
      graph+=txt(X(v),B+19,labelX(v),j===divs?'end':!j?'start':'middle',11);
    }
    if(constant!==null)graph+=txt(X(constant),B+19,fmt(constant,9),'middle',12);
    if(axisTime&&a===b)graph+=txt(X(a),B+19,stamp(a),'middle',12);
    const steps=type==='hist'&&!c.zoom?Math.min(4,y1):4;
    for(let j=0;j<=steps;j++){
      const v=type==='hist'&&!c.zoom?Math.round(y1*j/steps):y0+(y1-y0)*j/steps;
      if(settings.grid||!j)graph+=line(L,Y(v),R,Y(v));
      graph+=txt(L-10,Y(v)+4,tickText(v,y0,y1),'end',11);
    }
    graph+=line(L,T,L,B,'#92a7b1')+line(L,B,R,B,'#92a7b1');
    graph+='<text transform="translate(18 158) rotate(-90)" text-anchor="middle" font-size="12" fill="'+ink+'">'+h(trunc(c.yLabel,24))+'</text>';
    graph+=txt((L+R)/2,289,trunc(bottom,68),'middle',12,ink,550);
    const make=(i,s)=>'<g><title>'+h(s)+'</title>'+i+'</g>';
    if(type==='hist'){
      data.forEach((d,i)=>{
        const x=constant===null?X(d.lo):X(constant)-30,r=constant===null?X(d.hi):X(constant)+30;
        const text='['+fmt(d.lo)+', '+fmt(d.hi)+(i===n-1?']':')')+'   ·   '+d.count;
        marks+=make(box(x+1,Y(d.count),Math.max(.5,r-x-2),Math.max(0,Y(0)-Y(d.count)),color,2),text);
        if(n<=14&&d.count)marks+=txt((x+r)/2,Math.max(T+13,Y(d.count)-5),d.count,'middle',12,Y(d.count)<T+15?'#fff':ink,600);
        if(constant!==null)marks+=txt(X(constant)+46,(B+T)/2,t('所有有效事件同值','All valid events have this value'),'start',12);
      });
      lookup=x=>{
        const d=data.find((d,i)=>x>=d.lo&&(x<d.hi||i===n-1&&x<=d.hi))||(n===1?data[0]:null);
        return d?'['+fmt(d.lo,9)+', '+fmt(d.hi,9)+(d===data.at(-1)?']':')')+' · '+d.count:null;
      };
    }else if(type==='freq') {
      const points=[];
      let stroke='';
      for(const e of c.ordered){
        if(points.length&&points.at(-1).exceed===e.exceed)continue;
        points.push(e);
      }
      const thin=ranges(0,points.length-1,points.length>2500?Math.ceil(points.length/900):1,points.map(e=>e[c.metric]));
      stroke=thin.map((i,j)=>(j?'V':'M'+X(0)+' ')+Y(points[i][c.metric])+'H'+X(points[i].exceed)).join('');
      marks+=path(stroke,color);
      if(points.length<=300)for(const e of points)marks+=pt(X(e.exceed),Y(e[c.metric]),3.4,color);
      lookup=x=>{
        let l=0,r=points.length-1;
        while(l<r){const j=(l+r)>>1;if(points[j].exceed<x)l=j+1;else r=j;}
        const p=points[l],prev=points[l-1],e=prev&&x-prev.exceed<p.exceed-x?prev:p;
        return fmt(e.exceed)+'% · '+fmt(e[c.metric],9)+' '+c.unit+' · '+stamp(e.first);
      };
      if(points.length>2500)note+=' · '+t('密集阶梯已抽稀','Steps simplified');
    }else{
      const start=shape?a:Math.max(a,Math.floor(x0)),end=shape?b:Math.min(b,Math.ceil(x1));
      const step=Math.max(1,Math.ceil((end-start+1)/850));
      if(!shape&&type!=='residual'){
        let draw='',last=null,isolated=false;
        const flush=()=>{if(isolated)marks+=pt(X(last),Y(c.values[last]),2.8,color);isolated=false;};
        const picks=ranges(start,end,step,c.values);
        for (const i of picks){
          if(i===null){flush();last=null;continue;}
          draw+=(last===null?'M':'L')+X(i)+' '+Y(c.values[i]);
          isolated=last===null;last=i;
          if(settings.symbols&&picks.length<350)marks+=pt(X(i),Y(c.values[i]),2.4,color);
        }
        flush();
        marks+=path(draw,color,settings.thick?3:1.8);
        if(type==='timeline'&&finite(c.threshold))marks+=line(L,Y(c.threshold),R,Y(c.threshold),orange,'6 4');
      }
      if(type==='residual')marks+=line(L,Y(0),R,Y(0),ink,'4 3');
      if(shape)marks+=line(X(Math.min(x0,y0)),Y(Math.min(x0,y0)),X(Math.max(x1,y1)),Y(Math.max(x1,y1)),ink,'5 3');
      let density=false;
      if(dots){
        const occupied=new Set(),buffer=[];
        for (const [i,y] of c.obs){
          const x=c.values[i];
          if(i<start||i>end||!finite(x)||!finite(y))continue;
          const xx=X(shape?y:i),yy=Y(shape?x:type==='residual'?x-y:y);
          if(xx<L||xx>R||yy<T||yy>B)continue;
          if(c.obs.size>2500){
            const token=Math.floor(xx/2)*1000+Math.floor(yy/2);
            if(occupied.has(token)){density=true;continue;}
            occupied.add(token);
          }
          buffer.push([xx,yy,i]);
        }
        const r=buffer.length>500?1.65:3.5;
        for(const [xx,yy] of buffer)marks+=pt(xx,yy,r,type==='cal'?orange:color);
        if(shape)lookup=(x,y)=>{
          let hit=null,best=900;
          for(const [xx,yy,i] of buffer){
            const d=(xx-X(x))**2+(yy-Y(y))**2;
            if(d<best){best=d;hit=i;}
          }
          return hit==null?null:show(hit);
        };
      }
      function show(i) {
        const x=c.values[i],y=c.obs?.get(i);
        return stamp(i)+' · '+t('模拟 ','Model ')+fmt(x,8)+(dots?' · '+t('观测 ','Observed ')+fmt(y,8)+' · Δ '+fmt(finite(x)&&finite(y)?x-y:null,8):'')+' '+c.unit;
      }
      if(!shape)lookup=x=>show(cap(Math.round(x),a,b));
      if((!shape&&step>1&&type!=='residual')||density)note+=' · '+t('仅图形抽稀','Display thinned');
    }
    return {svg:'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 '+W+' '+H+'" width="'+W+'" height="'+H+'" role="img" aria-label="'+h(c.title)+'" font-family="Segoe UI, Microsoft YaHei UI, sans-serif"><title>'+h(c.title+' · '+c.subtitle)+'</title>'+
      content+graph+'<defs><clipPath id="fa7clip"><rect x="'+(L-3)+'" y="'+(T-4)+'" width="'+(wide+7)+'" height="'+(high+8)+'"/></clipPath></defs><g clip-path="url(#fa7clip)">'+marks+'</g>'+txt(18,311,trunc(note,95),'start',12,'#526d7a')+'</svg>',
      lookup,ix,iy,x0,x1,y0,y1,L,R,T,B};
  }

  const sessions=new WeakMap();
  const savedFields=new WeakMap();
  function bank(m){if(!savedFields.has(m))savedFields.set(m,new Map());return savedFields.get(m)}
  function register(m,p,field){
    if(!m?.ids?.[p.kind]?.includes(p.id)||!m.vars[p.kind]?.[p.var]||!field?.column?.size)return;
    bank(m).set(key(p.kind,p.id,p.var),{...field,id:p.id,synthetic:!!field.synthetic});
  }
  function lookup(m,p){return m?savedFields.get(m)?.get(key(p.kind,p.id,p.var)):null}
  function archive(m){
    const epoch=Date.parse(m.start+'Z'),out=[];
    for(const [tag,f] of bank(m)){
       if(!f.column.size)continue;
       const [kind,id,v]=JSON.parse(tag),values=[];
       for(const [time,y] of f.column)values.push([(time-epoch)/(m.step*1000),y]);
       values.sort((a,b)=>a[0]-b[0]);
       out.push({kind,id,v,headerUnit:!!f.unitGiven,synthetic:!!f.synthetic,tag:bindingText(m,kind,v),values});
    }
    return out;
  }
  function decode(m,rows){
    const fields=new Map(),epoch=Date.parse(m.start+'Z');
    need(Array.isArray(rows)&&rows.length<=50000,'size');
    for(const row of rows){
      const {kind,id,v,synthetic,tag,values}=row;
      need(['sub','node','link','sys'].includes(kind)&&m.ids[kind]?.includes(id)&&Number.isInteger(v)&&
        m.vars[kind]?.[v]&&tag===bindingText(m,kind,v)&&typeof synthetic==='boolean'&&!fields.has(key(kind,id,v)),'identity');
      need(Array.isArray(values)&&values.length>0&&values.length<=m.n&&values.length<=500000,'size');
      const column=new Map();
      let prev=-1;
      for(const pair of values){
        need(Array.isArray(pair)&&pair.length===2,'columns');
        const [i,y]=pair;
        need(Number.isInteger(i)&&i>prev&&i<m.n&&Number.isFinite(y)&&Math.abs(y)<1e100,'invalid');
        prev=i;column.set(epoch+i*m.step*1000,y);
      }
      fields.set(key(kind,id,v),{id,synthetic,column,restored:true,unitGiven:row.headerUnit===true?m.vars[kind][v].unit:'',stats:{
         matched:column.size,rows:column.size,outside:0,offGrid:0,missing:0,invalid:0,duplicates:0,conflicts:0}});
    }
    return fields;
  }
  function restore(m,fields){if(m){sessions.delete(m);savedFields.set(m,fields)}}

  let staging=[],noted='';
  function clearStage(){staging=[];noted='';window.Flow7Plots?.clearDraft?.()}
  function stagePanel(){
    if(document.getElementById('fa7stage'))return;
    const t=(cn,en)=>lang==='en'?en:cn;
    const d=document.createElement('dialog');d.className='f7fig';d.id='fa7stage';
    const q=k=>d.querySelector(k);
    const rows=staging.slice();
    d.innerHTML='<header>'+t('校准资料 · 运行前暂存','Calibration data · Stage before running')+'</header>'+
      '<p>'+t('先选择或粘贴资料，给每份资料取名。计算完成后，进入「校准对照」，选择对应变量，点「登记暂存资料」核对。暂存只在本次打开的工程中有效，未登记的内容不会写入工程包。','Choose a file or paste data, then name each entry. After running, select a variable in Calibration and register a staged file. Staging is temporary and excluded from saved workspaces.')+'</p>'+
      '<div><label>'+t('暂存清单','Staged')+'<select data-list></select></label><button data-new>'+t('新增','New')+'</button><button data-drop>'+t('移除暂存','Detach')+'</button></div>'+
      '<div><label>'+t('资料名','Label')+'<input type="text" maxlength="64" data-label></label>'+
      '<select data-kind><option value="txt">SWMM · TXT / DAT</option><option value="csv">CSV / TSV</option></select><button data-pick>'+t('选取本地文件…','Choose file…')+'</button></div>'+
      '<p>'+t('SWMM 文本按站点编号分块，再逐行填月/日/年、时刻和读数。CSV 用日期时间和实测值两列。原文件不变。','Use ID blocks followed by M/D/YYYY, time and readings in SWMM text. CSV uses date-time and observed values. The original file is untouched.')+'</p>'+
      '<textarea spellcheck="false"></textarea><section role="status"></section><footer><button data-add>'+t('加入清单或更新','Add / update')+'</button>'+
      '<button data-cancel>'+t('取消','Cancel')+'</button><button class="fgok" data-ok>'+t('确认暂存','Keep staged')+'</button></footer>';
    document.body.append(d);
    let index=-1;
    const note=msg=>q('section').textContent=msg;
    function show(i){
      index=i;
      q('[data-list]').innerHTML='<option value="-1">'+t('空白','Blank')+'</option>'+rows.map(({label},n)=>'<option value="'+n+'">'+h(label)+'</option>').join('');
      q('[data-list]').value=i;q('[data-drop]').disabled=i<0;
      q('[data-kind]').value=rows[i]?.kind||'txt';
      q('[data-label]').value=rows[i]?.label||'';
      q('textarea').value=rows[i]?.text||'';note('');
    }
    function update(){
       const label=q('[data-label]').value.trim(),kind=q('[data-kind]').value,text=q('textarea').value;
       if(!text.trim()&&!label&&index<0)return true;
       if(!text.trim()||!label||rows.some((r,k)=>k!==index&&r.label===label)){note(t('请填写独立的资料名与内容。','Enter a unique label and file content.'));return false}
       if(text.length>16*1024*1024||rows.filter((r,k)=>k!==index).reduce((s,r)=>s+r.text.length,text.length)>32*1024*1024||
         (index<0&&rows.length>=24)){note(t('单份上限 16 Mi 字符，共 32 Mi 字符、24 份。','Up to 24 files, 16 Mi characters each, 32 Mi total.'));return false}
       const i=index<0?rows.length:index;rows[i]={label,kind,text};
       show(i);note(t('已加入清单。确认后保留。','Added. Choose Keep staged to commit.'));return true;
    }
    q('[data-pick]').onclick=async()=>{
      try{
        const r=await api('readObserved',{});
        if(!r||!d.open)return;
        q('textarea').value=r;
        if(!q('[data-label]').value)q('[data-label]').value=t('资料 ','File ')+(rows.length+1);
      }catch(e){note(e.message)}
    };
    q('[data-list]').onchange=e=>show(+e.target.value);
    q('[data-new]').onclick=()=>show(-1);q('[data-add]').onclick=update;
    q('[data-drop]').onclick=()=>{rows.splice(index,1);show(rows.length?0:-1)};
    q('[data-cancel]').onclick=()=>d.close();q('[data-ok]').onclick=()=>{
      if(update()){staging=rows;noted=typeof source==='string'?source:'';d.close()}
    };
    d.addEventListener('keydown',e=>e.stopPropagation());d.onclose=()=>d.remove();show(rows.length?0:-1);d.showModal()
  }
  function open(request) {
    const t=(cn,en)=>lang==='en'?en:cn;
    if(document.getElementById('flow7analytics'))return;
    if(!meta?.n&&request==='calibration'&&!(typeof running!=='undefined'&&running))return stagePanel();
    if(!meta?.n||typeof running!=='undefined'&&running){
      toast(t('请先运行当前工程，待保存结果就绪后再分析。','Run this project and wait for saved results before opening this report.'),true);return;
    }
    const m=meta,epoch=Date.parse(m.start+'Z'),origin=startOf(typeof source==='string'?source:'');
    const stamp=i=>at(epoch+i*m.step*1000);
    const kinds={sys:t('全系统','System'),sub:t('子汇水区','Subcatchment'),node:t('节点','Node'),link:t('管段','Link')};
    const metrics={peak:t('最大值','Maximum'),sum:t('均值','Mean'),total:t('累计量','Integrated total'),
      span:t('事件历时','Duration'),active:t('有效时长','Active time'),interval:t('事件中心间距','Midpoint interval'),
      meanLoad:t('平均负荷率','Mean load rate'),peakLoad:t('峰值负荷率','Peak load rate'),load:t('累计负荷','Total load')};
    const periods={event:t('独立事件','Independent events'),day:t('按日','Daily'),month:t('按月','Monthly'),year:t('按年','Annual')};
    const views={timeline:t('过程线','Series'),table:t('事件表','Events'),hist:t('直方图','Histogram'),freq:t('超越频率','Exceedance')};
    const obsViews={cal:t('时序配对','Overlay'),scatter:t('观测与模拟','Scatter'),residual:t('残差','Residuals'),stations:t('各站汇总','Stations'),pairs:t('配对表','Pairs')};
    const errors={
      object:t('文件中的对象编号不属于所选类别，或首行缺对象编号。','Unknown object for this category, or a missing object ID.'),
      duplicate:t('同一编号只能有一组记录。','Use only one block per object.'),
      size:t('文件超过 16 MiB 或 50 万行，请拆分。','Split files larger than 16 MiB or 500,000 rows.'),
      encoding:t('文本含异常字符，请核对编码。','Check encoding and hidden characters.'),
      columns:t('列数不符。SWMM 水质文件须按工程顺序提供全部污染物。','Unexpected columns. SWMM quality files need all pollutants in project order.'),
      empty:t('文件为空或存在无记录的对象。','The file or one of its object blocks is empty.'),
      value:t('数值无效，请用小数点，缺测可填 NA。','Invalid value. Use a decimal point or NA for a gap.'),
      date:t('请使用月/日/年或自模拟起算的整日数，以及 hh:mm[:ss]。','Use M/D/YYYY or whole elapsed days with hh:mm[:ss].'),
      originTime:t('未找到明确模拟起点，请用月/日/年填写。','Missing simulation start. Supply calendar dates.'),
      noMatch:t('没有与保存时刻完全相同的有效记录，核对年份、起点和步长。','No exact matches. Check dates, start and reporting step.'),
      conflicts:t('同站同一时刻有不同读数，请先核实。','Conflicting readings for one location and time.'),
      identity:t('文件标识与对象或变量不符。','Object or variable binding does not match.'),
      model:t('文件是模拟序列，请改选观测文件。','Select observations instead of model output.'),
      header:t('无法识别表头，请核对日期和观测列。','Check the date and observation headers.'),
      separator:t('请核对分隔符，SWMM 分块文本请选 TXT。','Check delimiters. Select TXT for SWMM block data.'),
      origin:t('文件教学标记不一致。','Synthetic data label mismatch.'),
      unit:t('观测单位与当前结果不同，请先换算。','Observation units differ. Convert them before import.'),
      range:t('所选时段没有保存点。','No saved times within this range.'),
      invalid:t('检查阈值、间隔和起止时间。','Check the thresholds, gap and time limits.'),
      flow:t('当前结果缺少对应流量，无法计算负荷。','Missing companion flow for load calculations.'),
      stale:t('结果已变化，请关闭并重新打开。','Results changed. Close this window and reopen.'),
      grid:t('结果时间轴不完整。','Incomplete saved time series.'),
      large:t('这次导出超过 32 MiB，请缩短时间范围。','Export exceeds 32 MiB. Use a shorter window.')
    };
    errors.unsafeId=t('此对象编号不能直接写入 SWMM 文本，请使用 CSV。','Use CSV for IDs with spaces or semicolons.');
    errors.allPollutants=t('SWMM 水质文本须同时提供全部污染物。请用 CSV 导出此变量。','SWMM text requires every pollutant. Export this variable to CSV.');
    const langKey=lang==='en'?'en':'zh', defaultVar={sys:4,sub:4,node:0,link:0};
    const eligible=Object.keys(kinds).filter(k=>m.ids[k]?.length&&m.vars[k]?.length);
    if(!eligible.length){toast(errors.grid,true);return;}
    const now=document.querySelector('.rs-pick');
    const focused=now?.querySelector('[data-field="kind"]')?.value;
    const init=eligible.includes(focused)?focused:eligible[0];
    const initId=now?.querySelector('[data-field="id"]')?.value;
    const initVar=Number(now?.querySelector('[data-field="var"]')?.value);
    let s=sessions.get(m);
    if(!s){
      s={kind:init,id:m.ids[init].includes(initId)?initId:m.ids[init][0],
        v:m.vars[init][initVar]?initVar:(m.vars[init][defaultVar[init]]?defaultVar[init]:0),
        begin:0,end:m.n-1,epoch,step:m.step,period:'event',threshold:0,gap:6,minVolume:0,
        metric:'peak',absolute:false,mode:'events',ev:'timeline',ob:'cal',fields:bank(m),bin:0,
        settings:{grid:true,zero:true,symbols:true,thick:false,title:'',color:teal}};
      if(s.fields.size){
        const [kind,id,v]=JSON.parse(s.fields.keys().next().value);
        if(eligible.includes(kind))Object.assign(s,{kind,id,v});
      }
      sessions.set(m,s);
    }
    if(request==='calibration'||request==='events')s.mode=request;
    const dlg=document.createElement('dialog');
    dlg.id='flow7analytics';
    dlg.setAttribute('aria-labelledby','fa7head');
    document.body.append(dlg);
    const $=q=>dlg.querySelector(q), all=q=>[...dlg.querySelectorAll(q)];
    const label=(title,body)=>'<label>'+h(title)+body+'</label>';
    const opt=(v,name,k)=>'<option value="'+h(v)+'"'+(String(v)===String(k)?' selected':'')+'>'+h(name)+'</option>';
    const select=(id,items,k)=>'<select id="fa7'+id+'">'+items.map(([v,n])=>opt(v,n,k)).join('')+'</select>';
    const ck=(id,n,v=false)=>'<label class="fa7check"><input type="checkbox" id="fa7'+id+'"'+(v?' checked':'')+'>'+h(n)+'</label>';
    const btn=(id,n,cls='')=>'<button type="button" id="fa7'+id+'" class="'+cls+'">'+h(n)+'</button>';
    const entry=(id,v,min='')=>'<input type="number" step="any" '+(min!==''?'min="'+min+'"':'')+' id="fa7'+id+'" value="'+h(v)+'">';
    const prompt=(m,alert=false)=>'<div class="fa7note'+(alert?' fa7caution':'')+'">'+h(m)+'</div>';
    let revision=0,zoom=null,working=false;
    const cache=new Map();
    const variable=()=>m.vars[s.kind][s.v], dims=()=>measures(m,s.kind,s.v);
    const selection=()=>key(s.kind,s.id,s.v);
    const descriptor=()=>({kind:s.kind,id:s.id,...variable()});
    const title=()=> (s.kind==='sys'?kinds.sys:s.id)+' · '+variable()[langKey];
    const range=()=>stamp(s.begin)+' – '+stamp(s.end)+' · Δt '+m.step+' s';
    const fullLabel=()=>title()+' ('+variable().unit+')';
    const inMode=()=>s.mode==='events';
    const display=()=>inMode()?s.ev:s.ob;
    const unitFor=(metric,d)=>({span:'h',active:'h',interval:'h',load:d.mass,meanLoad:d.mass+'/s',peakLoad:d.mass+'/s',total:d.vol})[metric]||d.unit;
    const binding=()=>s.fields.get(selection());
    const location=()=>m.ids[s.kind].map(id=>s.fields.get(key(s.kind,id,s.v))).filter(Boolean);
    const metricKeys=d=>['peak','sum',...(d.vol&&!d.quality?['total']:[]),'span','active','interval',...(d.mass?['peakLoad','meanLoad','load']:[])];
    const busied=()=>!dlg.open||meta!==m;
    const message=(text,bad=true)=>{const n=$('#fa7alert');n.hidden=!text;n.textContent=text;n.classList.toggle('fa7bad',bad);};
    const fail=e=>{if(dlg.open)message((e.line?t('第 ','Line ')+e.line+' · ':'')+(errors[e.message]||e.message||String(e)));};
    function lock(yes){
      working=yes;$('#fa7work').inert=yes;$('#fa7busy').hidden=!yes;
      $('#fa7work').setAttribute('aria-busy',String(yes));
    }
    async function load(kind,id,v){
      const k=key(kind,id,v);
      need(!busied(),'stale');
      if(cache.has(k))return cache.get(k);
      const response=await api('series',{kind,id,var:v});
      need(!busied(),'stale');
      need(Array.isArray(response)&&response.length===m.n,'grid');
      if(cache.size>=Math.min(8,Math.max(1,Math.floor(1600000/m.n))))cache.delete(cache.keys().next().value);
      cache.set(k,response);
      return response;
    }
    const save=async(ext,body,stem)=>{
      need(!busied(),'stale');need(new TextEncoder().encode(body).length<=32*1024*1024,'large');
      const ok=await api('saveText',{name:'Flowline-'+stem+'.'+ext,ext,text:body});
      if(ok&&dlg.open)message(t('已保存 ','Saved ')+ext.toUpperCase(),false);
    };
    dlg.innerHTML='<header><div><h2 id="fa7head">'+t('事件统计与校准','Event statistics & calibration')+'</h2><span>'+h(stamp(0)+' – '+stamp(m.n-1)+'  ·  '+m.n+t(' 个保存点',' saved times')+'  /  '+m.step+' s')+'</span></div><div id="fa7busy" hidden>'+t('读取中…','Reading…')+'</div>'+btn('close',t('关闭  ×','Close  ×'))+'</header>'+
      '<div id="fa7alert" role="status" hidden></div><div id="fa7work"><aside></aside><main><nav></nav><div id="fa7content"></div></main></div>';
    const close=()=>{revision++;cache.clear();dlg.remove();};
    dlg.addEventListener('close',close,{once:true});
    dlg.addEventListener('keydown',e=>{if(e.key!=='F1')e.stopPropagation();});
    $('#fa7close').onclick=()=>dlg.close();
    dlg.showModal();
    const apply=fn=>async(...args)=>{
      if(working||busied())return;
      message('');try{await fn(...args);}catch(e){fail(e);}
    };
    function resetChoice(){
      s.threshold=0;s.absolute=false;s.metric='peak';s.minVolume=0;
      s.settings.title='';s.ev='timeline';s.ob='cal';
    }
    function changes(){
      const first=Date.parse($('#fa7from').value+'Z'),last=Date.parse($('#fa7to').value+'Z');
      const next={begin:Math.max(0,Math.ceil((first-epoch)/1000/m.step)),
        end:Math.min(m.n-1,Math.floor((last-epoch)/1000/m.step))};
      need(next.begin<=next.end,'range');
      if(inMode()){
        const read=(k,fallback)=>{
          const input=$('#fa7'+k);if(!input)return fallback;
          need(input.validity.valid,'invalid');
          return input.value===''?fallback:input.valueAsNumber;
        };
        next.threshold=read('threshold',null);
        next.minVolume=read('volume',0);
        next.gap=read('gap',0);
        need((next.threshold===null||finite(next.threshold))&&finite(next.gap)&&finite(next.minVolume),'invalid');
      }
      Object.assign(s,next);
    }
    function eventSelection(){
      const fields=['kind','id','period','metric','threshold','minVolume','absolute','gap','begin','end'];
      const snapshot=Object.fromEntries(fields.map(k=>[k,s[k]]));
      const rev=revision;
      window.Flow7Figures.selection({owner:dlg,m,inp:typeof source==='string'?source:'',mode:'events',
        title:t('事件统计设置','Event selection'),model:{...snapshot,var:s.v},
        active:()=>!busied()&&rev===revision&&inMode()&&!working,
        content({root,controls,choose,x,field,label}){
          const stat=()=>measures(m,x.kind,x.var);
          const number=(k,name,nonnegative=false)=>field(name,'<input data-d="'+k+'" type="number" step="any"'+
            (nonnegative?' min="0"':'')+' value="'+h(x[k]??'')+'">');
          function draw(){
            const d=stat(),keys=metricKeys(d);
            if(!keys.includes(x.metric))x.metric='peak';
            root.innerHTML='<div class="fg72grid">'+controls(x)+
              label('period',t('分组','Period'),Object.entries(periods),x.period)+
              label('metric',t('统计量','Statistic'),keys.map(k=>[k,metrics[k]+' ('+unitFor(k,d)+')']),x.metric)+
              number('threshold',t('值 > ','Value > ')+d.unit)+
              (d.vol?number('minVolume',t('累计 > ','Total > ')+d.vol,true):'')+
              (x.period==='event'?number('gap',t('最短分隔时间 (h)','Minimum separation (h)'),true):'')+
              (d.absolute?'<label class="fg72tick"><input type="checkbox" data-d="absolute"'+(x.absolute?' checked':'')+'>'+t('按流量绝对值分析','Use absolute flow')+'</label>':'')+
              '</div><div class="fg72status">'+t('阈值留空不筛选。累计填 0 表示不限。只计算实际保存的时刻。','Blank value removes the threshold. A total of 0 sets no minimum. Only saved samples are used.')+'</div>';
            choose(x,root,k=>{
              if(k!=='id'){
                x.threshold=0;x.absolute=false;x.metric='peak';x.minVolume=0;
              }
              draw();
            });
            for(const control of root.querySelectorAll('input[data-d]')){
              const k=control.dataset.d;
              control.oninput=control.onchange=()=>{x[k]=control.type==='checkbox'?control.checked:control.value};
            }
            root.querySelector('[data-d=metric]').onchange=e=>x.metric=e.target.value;
            root.querySelector('[data-d=period]').onchange=e=>{x.period=e.target.value;draw()};
          }
          draw();
          return ()=>{
            const read=(k,fallback)=>{
              const input=root.querySelector('[data-d="'+k+'"]');
              if(!input)return fallback;
              if(!input.validity.valid||input.value!==''&&!finite(input.valueAsNumber))throw Error(errors.invalid);
              return input.value===''?fallback:input.valueAsNumber;
            };
            x.threshold=read('threshold',null);x.minVolume=read('minVolume',0);x.gap=read('gap',s.gap);
            if(!stat().absolute)x.absolute=false;
            if(!metricKeys(stat()).includes(x.metric))throw Error(errors.invalid);
          };
        },
        commit(x){
          if(s.kind!==x.kind||s.id!==x.id||s.v!==x.var)s.settings.title='';
          for(const k of fields)s[k]=x[k];
          if(s.metric!==snapshot.metric&&s.ev==='timeline')s.ev='table';
          s.v=x.var;
          message('');render();
        }});
    }
    function controls() {
      const a=$('aside'),scroll=a.scrollTop;
      const d=dims(), cal=!inMode();
      const ids=m.ids[s.kind],hasData=location(), opts=metricKeys(d);
      if(!opts.includes(s.metric))s.metric='peak';
      const list=ids.map(id=>[id,id+(cal&&s.fields.has(key(s.kind,id,s.v))?'   ✓':'')]);
      let out='<div class="fa7tabs">'+btn('events',t('事件统计','Events'))+btn('calibration',t('校准对照','Calibration'))+'</div>';
      if(!cal&&window.Flow7Figures?.selection)out+=btn('draft',t('整窗设置…','Edit selection…'),'fg72launch');
      out+=label(t('对象类别','Object type'),select('kind',eligible.map(k=>[k,kinds[k]]),s.kind));
      if(s.kind!=='sys')out+=label(t('对象编号','Object ID'),select('id',list,s.id));
      out+=label(t('结果变量','Variable'),select('var',m.vars[s.kind].map((v,i)=>[i,v[langKey]+' ('+v.unit+')']),s.v));
      if(!cal){
        out+='<hr>'+label(t('分组','Period'),select('period',Object.entries(periods),s.period));
        out+=label(t('统计量','Statistic'),select('metric',opts.map(k=>[k,metrics[k]+' ('+unitFor(k,d)+')']),s.metric));
        if(d.absolute)out+=ck('absolute',t('按流量绝对值分析','Use absolute flow'),s.absolute);
        out+='<div class="fa7split">'+label(t('值 > ','Value > ')+d.unit,entry('threshold',s.threshold));
        if(d.vol)out+=label(t('累计 > ','Total > ')+d.vol,entry('volume',s.minVolume,0));
        out+='</div>';
        if(s.period==='event')out+=label(t('最短分隔时间 (h)','Minimum separation (h)'),entry('gap',s.gap,0));
        out+='<small>'+t('值留空即不筛选，累计填 0 表示不限。','Blank value includes all. Set total to 0 to disable.')+'</small>';
      }else{
        out+='<hr>'+btn('import',t('＋  导入校准文件','＋  Load calibration file'),'fa7primary')+
          '<small>'+t('SWMM 分块文本或单站 CSV。另存工作区时包含已配对读数。','SWMM blocks or one CSV station. Matched readings are included when saving a workspace.')+'</small>';
        if(m.ids.sub?.includes('S1')&&m.vars.sub.some(v=>v.code===4&&v.unit==='L/s')){
          out+=btn('lesson',t('试读 S1 教学记录','Try synthetic S1 data'));
        }
        if(staging.length){
          if(typeof source==='string'&&noted!==source)out+='<small>'+t('暂存后模型已改动，请重新核对编号与时钟。','Model changed since staging. Recheck IDs and times.')+'</small>';
          out+=select('staged',staging.map(({label},i)=>[i,label]),0)+btn('useStaged',t('登记暂存资料','Register staged file'));
        }
        if(hasData.length)out+='<small>'+hasData.length+t(' 个已登记对象，编号旁有 ✓',' registered. Look for ✓ beside the ID.')+'</small>';
        out+=btn('edit',t('编辑站点读数','Edit station readings'),'fa7link');
        if(binding()?.restored)out+='<small>'+t('工程包仅留匹配值。原始文件缺测与剔除记录未恢复。','Only matching values restored. Original gaps and import exclusions are unavailable.')+'</small>';
        if(binding())out+=btn('unbind',t('解除本站配对','Detach this station'),'fa7link');
      }
      out+='<details id="fa7range" '+(s.begin||s.end!==m.n-1?'open':'')+'><summary>'+t('保存时段','Saved time window')+'</summary>';
      out+=['from','to'].map((k,i)=>label(i?t('截至','To'):t('起始','From'),'<input id="fa7'+k+'" type="datetime-local" step="1" value="'+stamp(i?s.end:s.begin).replace(' ','T')+'">')).join('')+btn('full',t('恢复全时段','Full period'),'fa7link')+'</details>';
      out+=btn('apply',t('更新分析','Apply window & filters'),'fa7primary');
      a.innerHTML=out;a.scrollTop=scroll;
      if($('#fa7draft'))$('#fa7draft').onclick=eventSelection;
      for(const k of ['events','calibration']){
        const b=$('#fa7'+k);b.setAttribute('aria-pressed',String(s.mode===k));
        b.onclick=apply(()=>{if(k===s.mode)return;s.mode=k;s.settings.title='';return render();});
      }
      for(const k of ['kind','id','var','period','metric','absolute']){
        const o=$('#fa7'+k);if(!o)continue;
        o.onchange=apply(async()=>{
          try{changes();}catch(e){controls();throw e;}
          if(k==='kind'){
            s.kind=o.value;s.id=m.ids[s.kind][0];s.v=m.vars[s.kind][defaultVar[s.kind]]?defaultVar[s.kind]:0;resetChoice();
          }else if(k==='id'){s.id=o.value;s.settings.title='';}
          else if(k==='var'){s.v=+o.value;resetChoice();}
          else if(k==='absolute')s.absolute=o.checked;
          else s[k]=o.value;
          if(k==='metric'&&s.ev==='timeline')s.ev='table';
          await render();
        });
      }
      const station=$('#fa7id');
      if(station&&window.Flow7Figures?.pickObject&&typeof source==='string'&&source){
        const picker=document.createElement('button');picker.type='button';picker.id='fa7mapID';picker.className='fa7link';
        picker.textContent=t('从地图选取','Pick on map');
        const parent=station.closest('label')||station;
        parent.after(picker);
        picker.onclick=()=>window.Flow7Figures.pickObject({inp:source,kind:s.kind,list:m.ids[s.kind],current:station.value,apply:id=>{
          if(!station.isConnected||meta!==m)return;
          station.value=id;station.dispatchEvent(new Event('change',{bubbles:true}));
        }});
      }
      $('#fa7apply').onclick=apply(()=>{changes();return render();});
      $('#fa7full').onclick=apply(()=>{s.begin=0;s.end=m.n-1;return render();});
      if(cal) {
        $('#fa7import').onclick=apply(()=>readFile(false));
        if($('#fa7lesson'))$('#fa7lesson').onclick=apply(()=>readFile(true));
        if($('#fa7edit'))$('#fa7edit').onclick=editField;
      if($('#fa7useStaged'))$('#fa7useStaged').onclick=apply(()=>readFile(false,staging[+$('#fa7staged').value]));
      if($('#fa7unbind'))$('#fa7unbind').onclick=apply(()=>{s.fields.delete(selection());return render();});
      }
    }

    function viewButtons() {
      const items=inMode()?views:obsViews;
      $('nav').innerHTML=Object.entries(items).map(([k,n])=>'<button data-view="'+k+'" aria-pressed="'+(k===display())+'">'+n+'</button>').join('')+
        '<span></span>'+(!inMode()&&binding()&&s.ob!=='stations'?btn('txt',t('本站 TXT','Station TXT')):'')+
        btn('csv','CSV')+btn('svg','SVG')+btn('html','HTML');
      all('[data-view]').forEach(b=>b.onclick=apply(()=>{
        changes();
        if(inMode())s.ev=b.dataset.view;else s.ob=b.dataset.view;
        return render();
      }));
      $('#fa7svg').hidden=true;
      $('#fa7html').disabled=true;
      if($('#fa7txt'))$('#fa7txt').onclick=apply(()=>save('txt',stationText(m,s.kind,s.v,binding(),s.begin,s.end),'Station'));
      $('.fgprint7')?.remove();
      $('#fa7csv').disabled=true;
    }
    function exports(rows,stem){
      $('.fgprint7')?.remove();
      window.Flow7Figures?.attach($('#fa7csv').parentElement,dlg,rows,fullLabel()+' · '+(inMode()?t('事件','Events'):t('校准','Calibration')),api);
      $('#fa7csv').disabled=false;
      $('#fa7csv').onclick=apply(()=>save('csv',csv(rows()),stem));
      $('#fa7html').disabled=false;
      $('#fa7html').onclick=apply(()=>{
        const content=$('#fa7content');
        const paper=content.cloneNode(true);
        const svg=paper.querySelector('#fa7plot svg');
        if(svg){svg.removeAttribute('width');svg.removeAttribute('height');}
        paper.querySelectorAll('button,.fa7strip,#fa7style,.fa7page,.fa7bins').forEach(el=>{
          if(el.closest('td'))el.replaceWith(document.createTextNode(el.textContent));
          else el.remove();
        });
        paper.querySelectorAll('details').forEach(el=>el.open=true);
        const table=paper.querySelector('table');
        if(table){
          const span=content.querySelector('.fa7page span').textContent;
          const caption=document.createElement('caption');
          caption.textContent=t('仅当前表页 ','Current table page only ')+span+t(' · 全部数据请导出 CSV',' · CSV includes all rows');
          table.prepend(caption);
        }
        const style='@page{size:A4 landscape;margin:13mm}body{margin:18px auto;max-width:1100px;font:13px/1.5 Segoe UI,Microsoft YaHei UI,sans-serif;color:#16394c}h2{font-size:18px}section,.fa7heading{display:flex;gap:20px;justify-content:space-between}.fa7cards{border-block:1px solid #c8ded9;margin:12px 0;padding:10px}.fa7cards strong{display:block;color:#00685e;font-size:16px}svg{display:block;width:100%;max-height:105mm;break-inside:avoid}table{border-collapse:collapse;font-size:10px;width:100%;table-layout:fixed;overflow-wrap:anywhere}tr{break-inside:avoid}td,th{padding:4px;text-align:right;border-bottom:1px solid #d5e3e8}caption{text-align:left;margin:10px 0}details,.fa7note{margin:6px 0;font-size:12px}.fa7caution{color:#8e3e16}';
        const title=inMode()?t('事件统计','Event statistics'):t('校准对照','Calibration');
        const print='<!doctype html><html lang="'+langKey+'"><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'"><title>Flowline · '+title+'</title><style>'+style+'</style><body><h2>Flowline · '+title+'</h2>'+paper.innerHTML+'</body></html>';
        return save('html',print,stem);
      });
    }
    function area(value){
      const n=$('#fa7content');n.innerHTML=value;n.scrollTop=0;return n;
    }
    const cards=items=>'<section class="fa7cards">'+items.map(([k,v])=>'<div><span>'+h(k)+'</span><strong title="'+h(v)+'">'+h(v)+'</strong></div>').join('')+'</section>';
    const heading=(label,sub=range())=>'<div class="fa7heading"><strong>'+h(label)+'</strong><span>'+h(sub)+'</span></div>';
    function table(head,rows,n,drill=null){
      let where=0;
      const target=$('#fa7table'),pageSize=60;
      const draw=()=>{
        const stop=Math.min(where+pageSize,n);
        target.innerHTML='<div class="fa7page"><span>'+(n?where+1:0)+' – '+stop+' / '+n+'</span>'+btn('prev','‹')+btn('next','›')+'</div><div class="fa7scroll"><table><thead><tr>'+head.map(v=>'<th>'+h(v)+'</th>').join('')+'</tr></thead><tbody>'+
          Array.from({length:stop-where},(_,j)=>{
            const i=where+j;
            return '<tr>'+rows(i).map((v,k)=>'<td>'+(k===0&&drill?'<button data-pick="'+i+'">'+h(v)+'</button>':h(typeof v==='number'?fmt(v,8):v??'—'))+'</td>').join('')+'</tr>';
          }).join('')+'</tbody></table></div>';
        $('#fa7prev').disabled=!where;$('#fa7next').disabled=stop===n;
        $('#fa7prev').onclick=()=>{where-=pageSize;draw();};$('#fa7next').onclick=()=>{where+=pageSize;draw();};
        if(drill)all('[data-pick]').forEach(b=>b.onclick=apply(()=>drill(+b.dataset.pick)));
      };
      draw();
    }
    const graphUI=()=>'<div id="fa7plot"></div><div class="fa7strip"><span id="fa7cursor"></span>'+
      btn('fit',t('复位','Reset'))+btn('options',t('图形设置','Style'))+'</div><div id="fa7style" hidden></div>';
    function paint(spec){
      
      const canvas=$('#fa7plot'), style=$('#fa7style'), cursor=$('#fa7cursor');
      style.innerHTML=label(t('图名','Title'),'<input type="text" id="fa7title" maxlength="42" value="'+h(s.settings.title)+'" placeholder="'+h(spec.title)+'">')+
        label(t('主色','Color'),'<input type="color" id="fa7color" value="'+s.settings.color+'">')+
        ck('grid',t('网格','Grid'),s.settings.grid)+ck('zero',t('含零点','Include zero'),s.settings.zero)+
        (['cal','timeline'].includes(spec.type)?ck('symbols',t('标点','Markers'),s.settings.symbols)+ck('thick',t('粗线','Bold line'),s.settings.thick):'');
      style.insertAdjacentHTML('beforeend','<div class="fa7bounds">'+
        label(t('纵轴下限','Y minimum'),entry('min',''))+
        label(t('纵轴上限','Y maximum'),entry('max',''))+
        btn('axes',t('应用范围','Set scale'))+btn('auto',t('自动','Auto'))+'</div>');
      const repaint=()=>{
        const a=chart({...spec,settings:s.settings,zoom,t,stamp});
        canvas.innerHTML=a.svg;
        const svg=canvas.firstChild;
        const hint=t('悬停看数值，拖框放大，Ctrl 拖动平移，双击复位。','Hover for values. Drag to zoom, Ctrl-drag to pan, double-click to reset.');
        cursor.textContent=hint;
        $('#fa7fit').disabled=!zoom&&!spec.bounds;
        let drag=null;
        const local=e=>{
          const p=new DOMPoint(e.clientX,e.clientY).matrixTransform(svg.getScreenCTM().inverse());
          return [cap(p.x,a.L,a.R),cap(p.y,a.T,a.B)];
        };
        svg.onpointerdown=e=>{
          if(e.button!==0)return;
          const [x,y]=local(e);
          svg.setPointerCapture(e.pointerId);
          const marker=document.createElementNS('http://www.w3.org/2000/svg','rect');
          marker.setAttribute('fill','#087e7817');marker.setAttribute('stroke',teal);
          svg.append(marker);drag={x,y,marker,pan:e.ctrlKey};
        };
        svg.onpointermove=e=>{
          const [x,y]=local(e);
          cursor.textContent=a.lookup(a.ix(x),a.iy(y))||hint;
          if(!drag)return;
          const {marker,x:X,y:Y}=drag;
          for(const [k,v] of Object.entries({x:Math.min(x,X),y:Math.min(y,Y),width:Math.abs(x-X),height:Math.abs(y-Y)}))marker.setAttribute(k,v);
        };
        svg.onpointerleave=()=>{if(!drag)cursor.textContent=hint;};
        svg.onpointercancel=()=>{drag?.marker.remove();drag=null;};
        svg.onpointerup=e=>{
          if(!drag)return;
          const [x,y]=local(e),{marker,x:X,y:Y,pan}=drag;
          marker.remove();drag=null;
          if(pan){
            if(!zoom)return;
            const dx=a.ix(X)-a.ix(x),dy=a.iy(Y)-a.iy(y);
            const slide=(d,x,y,p,q)=>cap(d,p-x,q-y);
            const bound=chart({...spec,settings:s.settings,zoom:null,t,stamp});
            const u=slide(dx,a.x0,a.x1,bound.x0,bound.x1),v=slide(dy,a.y0,a.y1,bound.y0,bound.y1);
            zoom=[a.x0+u,a.x1+u,a.y0+v,a.y1+v];
          }else if(e.shiftKey&&x<X)zoom=null;
          else if(Math.abs(x-X)>12&&Math.abs(y-Y)>10){
            const u=a.ix(Math.min(x,X)),v=a.ix(Math.max(x,X)),w=a.iy(Math.max(y,Y)),z=a.iy(Math.min(y,Y));
            if(!(u<v&&w<z)||(['cal','timeline','residual'].includes(spec.type)&&v-u<1))return;
            zoom=[u,v,w,z];
          }else return;
          repaint();
        };
        svg.ondblclick=$('#fa7fit').onclick=$('#fa7auto').onclick=()=>{
          zoom=null;spec.bounds=null;$('#fa7min').value=$('#fa7max').value='';message('');repaint();
        };
        $('#fa7svg').hidden=false;
        $('#fa7svg').onclick=apply(()=>save('svg',a.svg,'Graph-'+spec.type));
      };
      $('#fa7axes').onclick=apply(()=>{
        const lower=$('#fa7min').valueAsNumber,upper=$('#fa7max').valueAsNumber;
        need(finite(lower)&&finite(upper)&&upper>lower&&finite(upper-lower)&&
          Math.max(Math.abs(lower),Math.abs(upper))<=1e50&&upper-lower>=1e-50,
          t('请填写有效的上、下限，并使上限大于下限。','Supply finite bounds with maximum greater than minimum.'));
        zoom=null;spec.bounds=[lower,upper];repaint();
        message(t('自定义纵轴可能裁去部分数据。双击图形恢复。','The custom scale can clip values. Double-click to reset.'),false);
      });
      for(const k of ['title','grid','zero','symbols','thick','color']){
        const input=$('#fa7'+k);if(!input)continue;
        input.onchange=()=>{s.settings[k]=input.type==='checkbox'?input.checked:input.value;repaint();};
      }
      $('#fa7options').onclick=()=>{style.hidden=!style.hidden;};
      repaint();
    }
    function eventPanel(a,q){
      const d=dims(), info=events(a,q,d,s);
      const {ordered,stats,recurrence}=rank(info.list,s.metric,s,info.lost);
      const unit=unitFor(s.metric,d),measureLabel=metrics[s.metric]+' ('+unit+')',g=s.ev;
      const w=t('筛选后','Retained')+' '+info.list.length+t(' 场',' events')+' · '+t('有效统计','Valid')+' '+stats.n;
      const filter=[periods[s.period],s.threshold===null?t('无值阈值','No value filter'):'> '+s.threshold+' '+d.unit,
        ...(s.minVolume>0?['> '+s.minVolume+' '+d.vol]:[]),...(s.period==='event'?[t('分隔 ','Gap ')+s.gap+' h']:[]),
        ...(s.absolute?[t('流量绝对值','Absolute flow')]:[])].join(' · ');
      const summaryRows=[[t('序列','Series'),fullLabel()],[t('时段','Window'),range()],[t('筛选','Selection'),filter],
        [t('统计量','Statistic'),measureLabel],[t('事件数','Events'),info.list.length],[t('有效统计','Valid statistics'),stats.n],
        [t('均值','Mean'),stats.mean],[t('样本标准差','Sample SD'),stats.sd],[t('样本偏度','Sample skewness'),stats.skew],
        [t('最小值','Min'),stats.lo],[t('最大值','Max'),stats.hi],[t('缺测','Missing'),info.lost],
        [t('不超阈值点','Below or equal'),info.below],[t('累计量剔除场次','Total-filtered events'),info.filtered]];
      const intro=heading(fullLabel()+(s.absolute?' · |Q|':''))+
        cards([[t('场次','Events'),info.list.length],[t('有效数','Valid'),stats.n],[t('均值','Mean'),fmt(stats.mean)],
          [t('最大值','Maximum'),fmt(stats.hi)],[t('样本标准差','Sample SD'),fmt(stats.sd)],[t('偏度','Skewness'),fmt(stats.skew)]])+
        '<div class="fa7metric">'+h(measureLabel+'   ·   '+filter)+'</div>';
      const head=[t('秩次','Rank'),measureLabel,t('≥ 此值 (%)','≥ value (%)'),t('首个有效时刻','First retained'),
        t('末个有效时刻','Last retained'),t('最大值时刻','Time of max'),t('有效点数','Samples'),
        ...metricKeys(d).filter(k=>k!==s.metric).map(k=>metrics[k]+' ('+unitFor(k,d)+')'),t('经验间隔 (年)','Empirical interval (yr)')];
      const orderedRows=ordered.length===info.list.length?ordered:ordered.concat(info.list.filter(e=>!finite(e[s.metric])));
      const row=i=>{
        const e=orderedRows[i];
        return [e.rank,e[s.metric],e.exceed,stamp(e.first),stamp(e.last),stamp(e.at),e.n,
          ...metricKeys(d).filter(k=>k!==s.metric).map(k=>e[k]),e.years];
      };
      const conditions=t('仅使用 OUT 保存点。每个有效点按一个报告步长矩形积分，累计量是估值。','Saved OUT samples only. Totals use one reporting step per retained value and are estimates.');
      let notes=prompt(conditions);
      if(d.mass)notes+=prompt(t('负荷按浓度 × 同时刻流量绝对值计算。配套流量取分区径流、节点总入流或管段流量，累计阈值筛选对应水量。','Load = concentration × absolute runoff, total node inflow or link flow at the same time. The total filter applies to water volume.'));
      if(d.absolute&&!s.absolute)notes+=prompt(t('管段流量保留符号。阈值 0 会排除反向流；要比较两个方向的流量大小，请勾选绝对值。','Link flow is signed. Threshold 0 excludes reverse flow. Select absolute flow to include either direction.'));
      if(info.lost||info.filtered)notes+=prompt(t('缺测点 ','Missing ')+info.lost+' · '+t('累计量剔除场次 ','Removed by total ')+info.filtered,!!info.lost);
      if(s.metric==='interval')notes+=prompt(t('相邻保留事件首末有效时刻的中点差。首场无前项，间距留空。','Differences between midpoints of consecutive retained events. No interval for the first event.'));
      const eventRule=s.period==='event'?t('连续有效点为同一事件。中间未达标时长严格小于分隔时间才合并，缺测断开。历时包含合并间隔，均值和累计不含间隔。','Consecutive hits form an event. Merge only gaps shorter than the separation. Missing samples break events. Span includes gaps, means and totals exclude them.'):
        t('按保存点所在日历时段分组，首末可能不完整。无有效点的时段不计入，事件历时取首至末有效点并加一步。','Group by saved clock date. Edge periods may be partial. Empty groups are omitted. Duration spans the first to last retained sample plus one step.');
      const detail=t('频率按事件数计算，等值同秩。样本标准差需至少两场，校正偏度需至少三场且有变化。','Frequencies count events. Ties share rank. Sample SD needs two values, adjusted skewness needs three with variation.');
      const years=recurrence?t('经验间隔按所选时长（年）除以达到或超过该值的事件数。仅描述样本，不代表设计重现期。','Empirical interval = window years / count at or above this magnitude. This is a sample interval, not a design return period.'):
        t('未满 365.25 天、存在缺测或有效事件不足两场时，不估算以年计的经验间隔。','Year intervals are withheld for windows shorter than 365.25 days, gaps or fewer than two valid events.');
      let body='';
      const noEvents=prompt(info.list.length?t('无有效统计值，请检查所选统计量。','No valid statistics. Check the metric.'):t('没有符合筛选条件的事件。请降低阈值或扩大时段。','No qualifying events. Reduce thresholds or extend the window.'),true);
      if(g==='table')body=info.list.length?'<div id="fa7table"></div>':noEvents;
      else if(g==='timeline'||stats.n){
        body=graphUI();
        if(g==='hist')body+='<div class="fa7bins">'+label(t('分组数','Bins'),'<input id="fa7bins" min="1" max="40" type="number" value="'+(s.bin||'')+'" placeholder="'+t('自动','Auto')+'">')+'<span>'+t('左闭右开，最后一组含最大值。','Last bin includes the upper bound. Other bins exclude it.')+'</span></div>';
        if(!stats.n)body+=noEvents;
      }else body=noEvents;
      area(intro+body+notes+'<details><summary>'+t('统计口径与年间隔','Method & annual interval')+'</summary>'+prompt(eventRule)+prompt(detail)+prompt(years)+'</details>');
      const buckets=g==='hist'?bins(ordered.map(e=>e[s.metric]),s.bin):[];
      exports(()=>[...summaryRows,[conditions],[eventRule],[detail],[years],[],head,
        ...orderedRows.map((_,i)=>row(i)),...(g==='hist'?[[],[t('下界','Lower'),t('上界','Upper'),t('场次','Events')],...buckets.map(d=>[d.lo,d.hi,d.count])]:[]),
        ...(g==='timeline'?[[],[t('保存时刻','Saved time'),fullLabel()],...a.slice(s.begin,s.end+1).map((v,j)=>[stamp(s.begin+j),s.absolute&&finite(v)?Math.abs(v):v])]:[])],'Events');
      if(g==='table'&&info.list.length)table(head,row,info.list.length);
      if(!$('#fa7plot'))return;
      const time=g==='timeline';
      paint({...s,type:g,title:fullLabel(),subtitle:range()+' · '+(time?'':w),legend:time?t('保存序列','Saved values'):measureLabel,
        xLabel:time?t('模型时间','Model time'):g==='hist'?measureLabel:t('等于或超过该值的事件占比 (%)','Events at or above value (%)'),
        yLabel:time?d.unit:g==='hist'?t('场次','Events'):unit,foot:filter+(time&&s.threshold!==null?t(' · 橙色虚线为阈值',' · Dashed line = threshold'):''),
        values:s.absolute?a.map(x=>finite(x)?Math.abs(x):null):a,ordered,buckets,stats,unit:time?d.unit:unit});
      if($('#fa7bins'))$('#fa7bins').onchange=apply(()=>{
        const e=$('#fa7bins');if(!e.validity.valid){e.reportValidity();return;}
        s.bin=+e.value;zoom=null;eventPanel(a,q);
      });
    }

    function editField(){
      if($('#fa7stationEdit'))return;
      const f=binding(),d=document.createElement('dialog');
      d.id='fa7stationEdit';d.className='fa7modal';
      dlg.append(d);
      const list=f?[...f.column].sort(([a],[b])=>a-b).map(([ms,v])=>at(ms)+'\t'+v).join('\n'):'';
      d.innerHTML='<h2>'+t('编辑站点读数','Edit station readings')+'</h2><b>'+h(fullLabel())+'</b>'+
        '<p>'+t('每行填写模型日期、时刻与观测值。仅接受报告时刻，不插值。留空行表示跳过。确认后替换本站全时段登记数据，原文件保持不变。','One model date, time and observation per line. Saved times only. Blank lines are ignored. Applying replaces this station across the complete period. The source file is unchanged.')+'</p>'+
        '<p>'+h(stamp(0)+' – '+stamp(m.n-1)+' · '+m.step+' s')+'</p>'+
        '<textarea spellcheck="false" placeholder="'+h(stamp(0))+'    '+h(variable().unit)+'"></textarea>'+
        '<label><input type="checkbox" '+(f?.synthetic?'checked disabled':'')+'> '+t('教学合成数据','Synthetic teaching data')+'</label>'+
        '<p data-warning role="alert"></p><footer><button data-cancel>'+t('取消','Cancel')+'</button>'+
        '<button data-save class="fa7primary">'+t('替换本站','Apply readings')+'</button></footer>';
      const q=k=>d.querySelector(k);q('textarea').value=list;
      q('[data-cancel]').onclick=()=>d.close();
      q('[data-save]').onclick=async()=>{
        let line=0;
        try{
          if(m!==meta||s.id==null)throw Error(t('计算已更换。','Results changed.'));
          const r=q('textarea').value;
          if(r.length>16*1024**2)throw Error(t('请分段核对，输入超过 16 MB。','Input exceeds 16 MB.'));
          const column=new Map();
          for(const text of r.split(/\r?\n/)){
            line++;
            if(!text.trim())continue;
            const hit=text.trim().match(/^(\d{4}-\d\d-\d\d)[ T](\d\d:\d\d(?::\d\d)?)\s*[,\s]\s*([+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)$/);
            if(!hit)throw Error(t('格式示例 ','Format ')+stamp(0)+'    1.25');
            const stamp0=hit[1]+' '+hit[2]+(hit[2].length===5?':00':''),ms=Date.parse(stamp0.replace(' ','T')+'Z'),i=(ms-epoch)/(m.step*1000),y=Number(hit[3]);
            if(!Number.isInteger(i)||i<0||i>=m.n||stamp(i)!==stamp0)throw Error(t('并非当前工程的报告时刻。','Not a saved model time.'));
            if(column.has(ms))throw Error(t('同一时刻重复。','Duplicate time.'));
            if(!Number.isFinite(y)||Math.abs(y)>=1e100)throw Error(t('数值超出范围。','Value out of range.'));
            column.set(ms,y);
          }
          if(!column.size)throw Error(t('至少填写一个有效读数。','Add at least one reading.'));
          s.fields.set(selection(),{id:s.id,column,synthetic:!!f?.synthetic||q('input').checked,unitGiven:'',
            stats:{matched:column.size,rows:column.size,missing:0,outside:0,invalid:0,offGrid:0,duplicates:0,conflicts:0}});
          s.ob='cal';d.close();await render();
        }catch(e){q('[data-warning]').textContent=(line?t('第 '+line+' 行 · ','Line '+line+' · '):'')+e.message}
      };
      d.onclose=()=>d.remove();d.showModal();
    }
    async function readFile(lesson,staged=null){
      const previous=$('.fa7modal');
      if(previous?.open)return;
      previous?.remove();
      const holder=document.createElement('dialog');
      holder.className='fa7modal';holder.setAttribute('aria-labelledby','fa7label');
      dlg.append(holder);
      const find=k=>holder.querySelector('#fa7'+k);
      let fields=[], kind=lesson?'sub':s.kind, id=lesson?'S1':s.id;
      const v=lesson?m.vars.sub.findIndex(v=>v.code===4):s.v, variable=m.vars[kind][v];
      const unit=variable.unit, name=kinds[kind]+' · '+variable[langKey]+' ('+unit+')';
      const poll=m.vars[kind].filter(x=>x.code>=qualityStart[kind]);
      const info=t('按对象编号分块，每个编号单独一行，之后逐行填月/日/年、时刻、读数。也可用从模拟起点开始的整日数和经过的时分。分号后可写备注。','One ID per block, then M/D/YYYY, time and reading per row. Or use whole elapsed days plus elapsed time from simulation start. Comments follow a semicolon.');
      const explain=t('用此对象的观测列及模型日历时间，保留单位。原始资料没有身份码时须自行核对站点、变量与单位。','Use observed values for this ID with model calendar times. Confirm the station, quantity and units if the file has no identity tag.');
      const chosen=t('本次计算','This run')+' · '+name;
      holder.innerHTML='<h2 id="fa7label">'+t('登记校准记录','Register observations')+'</h2>'+prompt(chosen)+
        (lesson?prompt(t('合成教学记录，仅用于练习。','Synthetic teaching data for practice only.'),true):
          label(t('文件格式','Format'),select('format',[['txt',t('SWMM 分块文本 · TXT / DAT','SWMM blocks · TXT / DAT')],['csv',t('单站 · CSV / TSV','Single location · CSV / TSV')]],'txt'))+
          '<div id="fa7formathelp"></div>'+btn('pick',t('选取本地文件…','Choose a local file…'),'fa7primary'))+
        '<div id="fa7review"></div><div id="fa7error" role="alert"></div><footer>'+btn('cancel',t('取消','Cancel'))+btn('confirm',t('确认登记','Register'),'fa7primary')+'</footer>';
      const reset=()=>{fields=[];find('confirm').disabled=true;find('review').innerHTML='';find('error').textContent='';};
      reset();
      function help(){
        reset();
        find('formathelp').innerHTML=find('format').value==='txt'?prompt(info)+
          (variable.code>=qualityStart[kind]?prompt(t('各污染物按以下次序填列，仅读取所选变量。','Supply pollutants in this order. Only the selected one is read.')+' '+poll.map(x=>x.en+' ('+x.unit+')').join(', ')):'')+
          prompt(t('模拟起点  ','Simulation start  ')+(finite(origin)?at(origin):'—')+t('  ·  未知编号或冲突值会中止导入。','  ·  Unknown IDs or conflicting readings stop import.')):
          prompt(id+' · '+explain);
      }
      const read=async()=>{
        const txt=!lesson&&find('format').value==='txt';
        reset();
        try{
          if(!lesson)find('format').disabled=find('pick').disabled=true;
          const raw=staged?staged.text:await api(lesson?'observedExample':'readObserved',{});
          if(raw==null||!holder.open||busied())return;
          if(txt)fields=calibration(raw,m,kind,v,origin);
          else{
            const field=FieldCSV.parse(raw,{first:epoch,step:m.step,count:m.n,unit,target:{...variable,kind,id}});
            if(field.error)throw Object.assign(Error(field.error),{line:field.line});
            field.id=id;if(lesson)field.synthetic=true;
            fields=[field];
          }
          const taught=fields.some(f=>f.synthetic);
          const matched=fields.reduce((n,f)=>n+f.stats.matched,0);
          const replaces=fields.filter(f=>s.fields.has(key(kind,f.id,v))).length;
          const folded=fields.slice(0,60).map(f=>{
            const x=f.stats;
            return '<tr><td>'+h(f.id)+'</td><td>'+x.matched+'</td><td>'+x.missing+'</td><td>'+x.offGrid+'</td><td>'+x.outside+'</td><td>'+x.invalid+'</td><td>'+x.duplicates+'</td></tr>';
          }).join('');
          find('review').innerHTML=prompt(fields.length+t(' 个对象  ·  精确配对 ',' locations  ·  exact matches ')+matched+
            (replaces?t('  ·  将替换 ','  ·  replace ')+replaces:''),!!replaces)+
            '<div class="fa7scroll"><table><thead><tr>'+[t('编号','ID'),t('配对','Matched'),t('缺测','Missing'),t('错时','Off grid'),t('越界','Outside'),t('无效','Invalid'),t('重复','Duplicates')].map(u=>'<th>'+u+'</th>').join('')+'</tr></thead><tbody>'+folded+'</tbody></table></div>'+
            (fields.length>60?prompt(t('仅预览前 60 个。','Preview limited to 60 locations.')):'')+
            prompt(t('仅精确时刻参与配对。请核对每个站点和单位，SWMM 文本没有变量及单位标识。','Only exact timestamps are paired. Verify IDs and units. SWMM text blocks lack variable and unit tags.'))+
            ck('synth',t('这是合成教学数据','Synthetic teaching data'),taught)+
            ck('agree',t('已核对站点、变量、时钟与单位','I checked IDs, variable, clock and unit')+' · '+name);
          find('synth').disabled=taught;
          find('agree').onchange=()=>{find('confirm').disabled=!find('agree').checked;};
        }catch(e){
          reset();find('error').textContent=(e.line?t('第 ','Line ')+e.line+' · ':'')+(errors[e.message]||e.message);
        }finally{if(!lesson&&holder.open&&!staged)find('format').disabled=find('pick').disabled=false;}
      };
      holder.onclose=()=>holder.remove();find('cancel').onclick=()=>holder.close();
      find('confirm').onclick=apply(()=>{
        if(!fields.length||!find('agree').checked)return;
        for(const f of fields) {
          f.synthetic=f.synthetic||find('synth').checked;
          s.fields.set(key(kind,f.id,v),f);
        }
        s.kind=kind;s.id=fields.find(f=>f.stats.matched).id;s.v=v;
        s.settings.title='';s.ob=fields.length>1?'stations':'cal';
        if(lesson)resetChoice();
        holder.close();return render();
      });
      holder.showModal();
      if(staged){
        find('format').value=staged.kind;help();find('pick').hidden=true;
        find('label').textContent+=' · '+staged.label;await read();
      }else if(lesson)await read();
      else {help();find('format').onchange=help;find('pick').onclick=read;}
    }
    async function calPanel(a,rev){
      const loc=location(), f=binding(), d=dims(), u=d.unit, type=s.ob;
      const result=field=>field.synthetic?t('合成教学','Synthetic'):t('用户观测','User observations');
      const locHead=[t('编号','ID'),t('来源','Source'),t('有效对数','Pairs'),t('观测均值','Observed mean'),t('模拟均值','Model mean'),
        t('平均偏差','Bias'),'MAE','RMSE','NSE','Pearson r',t('配对峰差','Peak Δ'),t('峰时差 (s)','Lag (s)'),
        t('模拟峰已配对','Model max paired'),t('最长缺口 (步)','Longest gap (steps)'),t('时段外','Outside run'),t('错时','Off grid'),t('缺测','Missing'),t('无效','Invalid'),t('重复','Duplicates')];
      const locRow=(field,st)=>[field.id,result(field),st.n,st.meanY,st.meanX,st.bias,st.mae,st.rmse,st.nse,st.r,st.peakDiff,st.lag,
        st.n?st.peakCovered?t('是','Yes'):t('否','No'):null,st.longest,field.stats.outside,field.stats.offGrid,field.stats.missing,field.stats.invalid,field.stats.duplicates];
      const convention=t('偏差与残差均为模拟减观测。峰差取各自配对最大值之差，峰时差为正表示模拟偏晚。缺测不插值。','Error = model minus observed. Peak Δ compares the two matched maxima. Positive lag means a later model peak. No gap filling.');
      const note=t('并列峰、单点或模拟峰漏测时不报时差。观测无变化时 NSE 留空，任一序列无变化时相关系数留空。','Lag is withheld for ties, a single pair or an unpaired model maximum. Constant observations preclude NSE. Either constant series precludes correlation.');
      const unitNote=t('对应完整保存时刻。RMSE、MAE、均值、偏差与峰差的单位均为 ','Exact saved times. RMSE, MAE, means, bias and peak Δ are in ')+u;
      if(type==='stations'&&loc.length){
        const kindLabel=kinds[s.kind]+' · '+variable()[langKey]+' ('+u+')';
        const rows=[];
        for(const field of loc){
          if(rev!==revision||!dlg.open)return;
          area(heading(kindLabel)+prompt(t('正在配对 ','Matching ')+(rows.length+1)+' / '+loc.length));
          const values=field.id===s.id&&a?a:await load(s.kind,field.id,s.v);
          rows.push(locRow(field,paired(values,field,s)));
        }
        const count=rows.reduce((n,r)=>n+r[2],0);
        area(heading(kindLabel)+cards([[t('已登记','Registered'),rows.length],[t('有配对','With pairs'),rows.filter(r=>r[2]).length],
          [t('总对数','Total pairs'),count],[t('合成教学','Synthetic'),loc.filter(f=>f.synthetic).length]])+
          prompt(t('点编号查看该站。','Choose a station ID to inspect it. ')+unitNote)+
          '<div id="fa7table"></div>'+prompt(convention)+prompt(note));
        table(locHead,i=>rows[i],rows.length,i=>{s.id=loc[i].id;s.ob='cal';s.settings.title='';return render();});
        exports(()=>[[kindLabel,range()],[convention],[note],[],locHead,...rows],'Stations');
        return;
      }
      if(!f){
        area(heading(fullLabel())+'<div class="fa7empty"><strong>'+t('将保存结果与观测逐站配对','Pair saved results with field records')+'</strong>'+
          prompt(t('先选对象类别和结果变量，再导入分块文本或 CSV。分块文件中的编号必须存在于该类对象中。','Choose a category and variable, then load SWMM text blocks or CSV. IDs must exist in that category.'))+
          btn('start',t('导入校准文件','Load calibration data'),'fa7primary')+
          (loc.length?prompt(t('此对象尚未登记。切至各站汇总或在编号中选择 ✓。','Select a registered ID (✓) or the Stations tab.')):'')+'</div>');
        $('#fa7start').onclick=apply(()=>readFile(false));return;
      }
      const st=paired(a,f,s);
      const obs=new Map();
      for(const [ms,value] of f.column)obs.set((ms-epoch)/(1000*m.step),value);
      const head=[t('模型时刻','Model time'),fullLabel(),
        FieldCSV.tagged((f.synthetic?t('教学观测','Synthetic Observed'):t('观测','Observed'))+' ('+u+')',descriptor(),f),
        t('残差','Residual')+' ('+u+')'];
      const row=i=>{const j=s.begin+i,x=a[j],y=obs.get(j);return [stamp(j),x,y??null,finite(y)&&finite(x)?x-y:null];};
      const warn=!st.n?t('此时段无有效点对，请扩大时段。','No pairs. Extend the window.'):
        !st.peakCovered?t('缺少模拟最大值时刻的观测。','Missing observation at the model maximum.'):
        st.n===1?t('仅一点，无法判断趋势。','One pair cannot establish a trend.'):
        st.n<st.span?t('时段有缺测，观测峰可能遗漏。','Gaps can conceal the observed peak.'):'';
      const summary=heading(fullLabel()+' · '+result(f))+cards([
        [t('配对 / 保存','Pairs / saved'),st.n+' / '+st.span],[t('偏差','Bias'),fmt(st.bias)],['RMSE',fmt(st.rmse)],['MAE',fmt(st.mae)],['NSE',fmt(st.nse)],['Pearson r',fmt(st.r)]]);
      const times=t('配对峰差 ','Peak Δ ')+fmt(st.peakDiff)+' '+u+'   ·   '+t('峰时差 ','Lag ')+fmt(st.lag)+' s   ·   '+
        t('最长缺口 ','Longest gap ')+st.longest+t(' 步',' steps');
      area(summary+(warn?prompt(warn,true):'')+'<div class="fa7metric">'+h(times)+'</div>'+
        (type==='pairs'?'<div id="fa7table"></div>':st.n?graphUI():'')+prompt(convention)+prompt(note));
      exports(()=>Array.from({length:st.span+1},(_,i)=>i===0?head:row(i-1)),'Calibration');
      if(type==='pairs')return table(head,row,st.span);
      if(!st.n)return;
      const legend=type==='scatter'?t('虚线为 1∶1','Dashed 1:1 line'):type==='residual'?t('模拟 − 观测','Model − observed'):t('主线为模拟，橙点为观测','Model line · observed dots in orange');
      paint({...s,type,title:fullLabel()+' · '+result(f),subtitle:range()+' · '+result(f),legend,unit:u,
        xLabel:type==='scatter'?t('观测','Observed')+' ('+u+')':t('模型时间','Model time'),
        yLabel:(type==='scatter'?t('模拟 ','Model '):type==='residual'?'Δ ':'')+u,
        foot:st.n+'/'+st.span+' · RMSE '+fmt(st.rmse)+' '+u+' · NSE '+fmt(st.nse)+(warn?' · '+warn:''),values:a,obs});
    }
    async function render(){
      const rev=++revision;
      zoom=null;
      controls();viewButtons();lock(true);
      area(prompt(t('正在读取保存结果…','Reading saved results…')));
      try {
        const d=dims(),a=(!inMode()&&!binding())?null:await load(s.kind,s.id,s.v);
        const q=inMode()&&d.mass?await load(s.kind,s.id,d.flowIndex):null;
        if(rev!==revision||!dlg.open)return;
        if(inMode())eventPanel(a,q);
        else await calPanel(a,rev);
      }catch(e){if(rev===revision&&dlg.open){area('');fail(e);}}
      finally{if(rev===revision&&dlg.open)lock(false);}
    }
    return render();
  }
  if(typeof window!=='undefined')window.Flow7Analytics=Object.freeze({open,archive,decode,restore,register,lookup,clearStage});
  if(typeof module==='object'&&module.exports)module.exports={events,measures,summary,rank,bins,calibration,startOf,paired,chart,cell,stationText,open};
})();

