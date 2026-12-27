/* Offline observed series. UTC arithmetic represents the model's civil clock,
   not a timezone conversion. No resampling, interpolation or channel guessing. */
(() => {
  'use strict';
  const fail = code => { throw new Error(code); };
  const isDate = /^\d{4}[-/]\d{1,2}[-/]\d{1,2}$/;
  const full = /^(\d{4})([-/])(\d{1,2})\2(\d{1,2})[ T](\d{1,2}):(\d{2})(?::(\d{2}))?$/;
  function instant(s) {
    const f=full.exec(s);
    if(!f)return NaN;
    const y=+f[1],mo=+f[3],d=+f[4],h=+f[5],mi=+f[6],ss=+(f[7]||0);
    if(y<100||mo<1||mo>12||d<1||h>23||mi>59||ss>59)return NaN;
    const at=Date.UTC(y,mo-1,d,h,mi,ss);
    return new Date(at).getUTCDate()===d?at:NaN;
  }
  function delimiter(text){
    let quotes=false, comma=false,tab=false,semi=false;
    for(let i=0;i<text.length;i++){
      const c=text[i];
      if(c==='"'){if(quotes&&text[i+1]==='"')i++;else quotes=!quotes;}
      if(quotes)continue;
      if(c==='\n'||c==='\r'){if(tab||semi||comma)break;continue;}
      if(c===';')semi=true;
      if(c==='\t')tab=true;
      if(c===',')comma=true;
    }
    // Never let a comma in the value split a semicolon- or tab-separated record.
    if(tab&&semi||!tab&&!semi&&!comma)fail('separator');
    return tab?'\t':semi?';':',';
  }
  function* rows(text,sep){
    let fields=[], value='', q=false,closed=false,line=1,start=1;
    for(let i=0;i<=text.length;i++){
      const c=i===text.length?'\n':text[i];
      if(value.length>16384||fields.length>=96)fail('width');
      if(q){
        if(c==='"'){
          if(text[i+1]==='"'){i++;value+='"';}
          else {q=false;closed=true;}
        }else{if(c==='\n')line++;value+=c;}
        continue;
      }
      if(c===sep||c==='\r'||c==='\n'){
        fields.push(value.trim());value='';closed=false;
        if(c===sep)continue;
        if(c==='\r'&&text[i+1]==='\n')i++;
        if(fields.length>1||fields[0])yield [start,fields];
        fields=[];start=++line;
      }else if(c==='"'){
        if(closed||value.trim())fail('quotes');
        q=true;value='';
      }else if(!closed)value+=c;
      else if(c!==' '&&c!=='\t')fail('quotes');
    }
    if(q)fail('quotes');
  }
  const unitCode=value=>{
    let text=value.normalize('NFKC').replace(/\s+/g,'').replaceAll('^','').replaceAll('μ','u');
    const alias={CMS:'m3/s',LPS:'L/s',CFS:'ft3/s',GPM:'gal/min','l/s':'L/s','m3/sec':'m3/s','升/秒':'L/s','立方米/秒':'m3/s','米':'m','毫米':'mm'};
    if(/^(CMS|LPS|CFS|GPM|MGD|MLD)$/i.test(text))text=text.toUpperCase();
    return Object.hasOwn(alias,text)?alias[text]:text;
  };
  const teaching=/^(?:教学|合成|演示|synthetic\b|demo\b)/i;
  const observed=/^(?:(?:教学|合成|演示)\s*观测|(?:synthetic|demo)\s+(?:observed|observations?)|实测(?:值|流量|水深|水位)?|观测(?:值|流量|水深|水位)?|observed(?: value| flow| depth| stage)?|observations?|measured(?: value| flow| depth| stage)?|obs)$/i;
  // This descriptor prevents a site / variable mix-up. It is not authentication.
  // Percent escaping keeps punctuation and spreadsheet formula prefixes inert.
  const escapePart=s=>encodeURIComponent(String(s)).replace(/[!'()*]/g,
    ch=>'%'+ch.charCodeAt(0).toString(16).toUpperCase());
  function tagged(name,key,field){
    const parts=[key.kind,key.id,key.code,key.en,key.unit,field.synthetic?'T':'O',field.unitGiven?'H':'M'];
    return name+' [FL1|'+parts.map(escapePart).join('|')+']';
  }
  function unpack(raw){
    if(!/\[FL\d/i.test(raw))return {raw};
    const m=/^(.*?) \[FL1\|([^\]]+)\]$/.exec(raw);
    if(!m||/\[FL\d/i.test(m[1]))fail('identity');
    let pieces;
    try{pieces=m[2].split('|').map(decodeURIComponent);}
    catch(_){fail('identity');}
    const [kind,id,code,en,unit,source,origin]=pieces;
    if(pieces.length!==7||!['sys','sub','node','link'].includes(kind)||!id||!en||!unit||
       !/^\d+$/.test(code)||!['T','O'].includes(source)||!['H','M'].includes(origin)||
       pieces.some(x=>/[\x00-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufffd\ufeff]/.test(x)))fail('identity');
    return {raw:m[1],binding:{kind,id,code,en,unit,synthetic:source==='T',manual:origin==='M'}};
  }
  function label(raw){
    const text=raw.normalize('NFKC').trim();
    const m=/^(.*?)(?:\(([^()]*)\)|\[([^\[\]]*)\])$/.exec(text);
    if(!m){
      const trailing=/(?:^|[\s_:：-])((?:[cm]?m|ft|in|l|gal|m\^?3|ft\^?3|mg|ug|#)\s*\/\s*(?:s|sec|min|h|hr|d|l)|mm|cm|m|ft|in|m\^?3|ft\^?3|°[cf]|cms|lps|cfs|gpm|mgd|mld|米|毫米|升\/秒|立方米\/秒|%)$/i.exec(text);
      if(trailing)return {name:text.slice(0,trailing.index).trim(),unit:trailing[1]};
      return {name:text,unit:''};
    }
    return {name:m[1].trim(),unit:(m[2]||m[3]||'').trim()};
  }
  function schema(fields,res,unit,target){
    const name=fields[0],header=/^(?:time|date|datetime|date time|date\/time|timestamp|clock|model time|时刻|时间|日期|时间戳|模型时间|模型时刻|日期时间|采集时间|监测时间|观测时间)$/i.test(name);
    if(!header&&!/^\d{4}[-/]\d{1,2}[-/]\d{1,2}(?:[ T]|$)/.test(name))fail('header');
    const split=header?/^(date|日期)$/i.test(name)&&/^(time|时刻|时间|clock)$/i.test(fields[1]):isDate.test(name);
    const begin=split?2:1;
    if(fields.length<=begin)fail('columns');
    const meta=fields.slice(begin).map(v=>header?unpack(v):{raw:v});
    const available=meta.map(v=>label(v.raw));
    const obs=available.map((e,i)=>observed.test(e.name)?i:-1).filter(i=>i>=0);
    if(available.length>1&&(!header||obs.length!==1))fail('columns');
    const index=begin+(obs[0]??0);
    const val=available[index-begin];
    if(header){
      const cell=meta[index-begin], binding=cell.binding;
      if(meta.some(v=>v!==cell&&v.binding))fail('identity');
      if(binding){
        res.binding=binding;
        if(!observed.test(val.name)||teaching.test(val.name)!==binding.synthetic)fail('origin');
        if(!val.unit||unitCode(binding.unit)!==unitCode(val.unit)||unitCode(binding.unit)!==unitCode(unit))fail('unit');
        if(target&&(binding.kind!==target.kind||binding.id!==target.id||
          binding.code!==String(target.code)||binding.en!==target.en))fail('identity');
      }
      // Older Flowline series tables supplied the source in the first model
      // column. A flat two-column station file has no such provenance.
      if(target&&obs.length&&index>begin&&available[0].name.includes('·')){
        const original=available[0];
        const zh=target.kind==='sys'?'全系统':target.id;
        const en=target.kind==='sys'?'System':target.id;
        const variants=[zh+' · '+target.zh,en+' · '+target.en].map(v=>v.normalize('NFKC'));
        const raw=original.name;
        if(!variants.some(v=>raw===v||(/^\s*[-=+@]/.test(v)&&raw==="'"+v)))fail('identity');
        if(original.unit&&unitCode(original.unit)!==unitCode(unit))fail('unit');
        res.legacy=raw;
      }
      // A two-column Flowline model-only CSV is not a monitoring source.
      if(!obs.length&&/·|^(?:model|sim(?:ulated)?)(?:q|flow|level|stage|head|depth|runoff)$|^(?:q|flow|depth|level|stage|head|runoff)(?:sim|model|simulated)$|(?:^|[^A-Za-z])(?:model(?:led|ed)?|sim(?:ulation|ulated)?|computed|predicted)(?![A-Za-z])|模型|模拟|计算|预测/i.test(val.name))fail('model');
      if(!val.unit&&/[\[\]()]/.test(val.name))fail('unit');
      if(val.unit){
        const previous=label(val.name).unit;
        if(previous||unitCode(val.unit)!==unitCode(unit))fail('unit');
      }
      res.unitGiven=binding?.manual?'':val.unit;
      res.source=cell.raw;
      res.synthetic=teaching.test(val.name);
    }
    res.index=index;
    res.header=header;
    return {header,split,index,width:fields.length};
  }
  const numeric=/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[Ee][+-]?\d+)?$/;
  const missing=/^(?:|NA|N\/A|NAN|NULL|NODATA|缺测|无数据|—|--|-)$/i;
  function parse(text,options={}){
    const {first,step,count,unit}=options;
    const stats={matched:0,missing:0,invalid:0,duplicates:0,offGrid:0,outside:0,conflicts:0,rows:0};
    const column=new Map(), examples={},res={stats,column,examples,error:'',unitGiven:'',source:'',index:-1,header:false,synthetic:false};
    function note(key,line){stats[key]++;if(!examples[key])examples[key]=[];if(examples[key].length<3)examples[key].push(line);}
    try {
      if(!Number.isSafeInteger(first)||!Number.isSafeInteger(step)||step<1||!Number.isSafeInteger(count)||count<1||!Number.isSafeInteger(first+(count-1)*step*1000)||typeof unit!=='string')fail('grid');
      if(typeof text!=='string'||!text.trim())fail('empty');
      if(text.length>16*1024*1024)fail('size');
      text=text.replace(/^\ufeff/,'');
      if(/[\0-\x08\x0b\x0c\x0e-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufffd\ufeff]/.test(text))fail('encoding');
      const sep=delimiter(text);
      let layout=null,audit=false,firstRow=true;
      for(const [line,f]of rows(text,sep)){
        res.line=line;
        if(firstRow){
          firstRow=false;
          audit=['范围|项目|数值|单位或说明','Scope|Item|Value|Unit or note'].includes(f.join('|'));
          res.audit=audit;
        }
        if(!layout){
          // Only a tagged Flowline audit can supply its time series. Report
          // metadata must never be interpreted as measurements or row counts.
          if(audit){
            if(line>100||f.length!==4)fail('header');
            if(!['模型时刻','Model time'].includes(f[0]))continue;
            if(!/\[FL1\|/.test(f[2]))fail('header');
          }
          layout=schema(f,res,unit,options.target);
          if(layout.header)continue;
        }
        if(f.length!==layout.width)fail('columns');
        if(++stats.rows>500000)fail('size');
        const when=instant(layout.split?f[0]+' '+f[1]:f[0]);
        if(!Number.isFinite(when)){note('invalid',line);continue;}
        const raw=f[layout.index];
        if(missing.test(raw)){note('missing',line);continue;}
        // Reject rather than silently guessing e.g. 1,234 as 1.234 or 1234.
        if(raw.includes(','))fail('decimal');
        if(!numeric.test(raw)||!Number.isFinite(+raw)||Math.abs(+raw)>1e35){note('invalid',line);continue;}
        const v=+raw;
        if(v===0&&/[1-9]/.test(raw.split(/[Ee]/)[0])){note('invalid',line);continue;}
        if(v===-9999){note('missing',line);continue;}
        const index=(when-first)/(step*1000);
        if(index<0||index>count-1){note('outside',line);continue;}
        if(!Number.isInteger(index)){note('offGrid',line);continue;}
        if(column.has(when)){
          note(column.get(when)===v?'duplicates':'conflicts',line);
          continue;
        }
        column.set(when,v);
      }
      if(!layout)fail('header');
      if(stats.conflicts)fail('conflicts');
      if(!column.size)fail('noMatch');
      stats.matched=column.size;
      res.line=0;
    }catch(e){column.clear();res.error=e.message||'invalid';}
    return res;
  }
  function compare(model,field,step){
    let n=0,mx=0,my=0,vx=0,vy=0,cov=0,se=0,ae=0;
    let xPeak=null,yPeak=null,xAt=null,yAt=null,modelMax=null,gap=0,longest=0;
    model.forEach((x,i)=>{
      const y=field[i];
      if(Number.isFinite(x)&&(modelMax===null||x>modelMax))modelMax=x;
      if(!Number.isFinite(x)||!Number.isFinite(y)){longest=Math.max(++gap,longest);return;}
      gap=0;
      const dx=x-mx,dy=y-my;
      mx+=dx/++n;my+=dy/n;
      vx+=dx*(x-mx);vy+=dy*(y-my);cov+=dx*(y-my);
      se+=(x-y)**2;ae+=Math.abs(x-y);
      if(xPeak===null||x>xPeak){xPeak=x;xAt=i;}else if(x===xPeak)xAt=null;
      if(yPeak===null||y>yPeak){yPeak=y;yAt=i;}else if(y===yPeak)yAt=null;
    });
    const lag=n>=2&&xAt!==null&&yAt!==null?(xAt-yAt)*step:null;
    return {n,span:model.length,longest,r:vx>0&&vy>0?Math.max(-1,Math.min(1,cov/Math.sqrt(vx*vy))):null,
      rmse:n?Math.sqrt(se/n):null,mae:n?ae/n:null,nse:vy>0?1-se/vy:null,bias:n?mx-my:null,
      xPeak,yPeak,xAt,yAt,lag,peakCovered:n>0&&modelMax===xPeak,peakDiff:n?xPeak-yPeak:null};
  }
  globalThis.FieldCSV=Object.freeze({parse,compare,tagged});
})();
