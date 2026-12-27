/* Flowline: per-result plotting preferences and printable data views. No HTML is restored from a workspace. */
;window.Flow7Figures=(()=>{
 'use strict';
 const h=x=>String(x??'').replace(/[<>&"']/g,c=>({'<':'&lt;','>':'&gt;','&':'&amp;','"':'&quot;',"'":'&#39;'}[c]));
 const t=(cn,en)=>lang==='en'?en:cn;
 const fonts=['Segoe UI','Microsoft YaHei','Arial','Consolas','Times New Roman'];
 const colors=['#087e78','#dc782c','#406cc2','#9257ad','#ac485c','#5c8837','#b13154'];
 const defaults=new WeakMap();
 // v1 documents may predate these purely visual options. The fallback is
 // limited to this list; missing data bindings, colours, etc. still fail.
 const optionalStyle=new Set(['diagram','stacking','pieAngle','pieCircle','piePattern','titleInk','titleBold','titleItalic','labelMode','labelFont','labelSize','labelBold','labelItalic',
      'bold','italic','ink','legendBold','legendItalic','legendInk','lineVisible','markerVisible','clockFormat']);
 const fresh=()=>({
    diagram:'line',stacking:'none',pieAngle:0,pieCircle:true,piePattern:false,
    panel:'#ffffff',background:'#ffffff',gradient:'#ffffff',depth:30,raised:false,title:'',titleFont:fonts[0],titleSize:16,titleInk:'#143c51',titleBold:true,titleItalic:false,
    legend:true,legendColor:'#f4faf9',legendShadow:false,legendFrame:false,legendChecks:false,transparent:true,
    legendFont:fonts[0],legendSize:12,legendInk:'#335364',legendBold:false,legendItalic:false,position:'top',symbol:15,
    pipe:'#e8eff3',water:'#1682c2',pipesOnly:false,labelsTop:false,labelsPlot:true,arrows:0,nodeSize:11,
    axes:['x','left','right'].map((_,i)=>({name:'',min:'',max:'',step:'',precision:'auto',clockFormat:'auto',grid:i===1,invert:false,font:fonts[0],size:11,bold:false,italic:false,ink:i===2?'#ac5926':'#3e6076'})),
    lines:colors.map((color,i)=>({name:'',hide:false,lineVisible:true,markerVisible:true,color,width:2.2,dash:'solid',marker:'auto',markerColor:color,
      radius:3,fill:i?'none':'auto',fillColor:color,showValues:false,labelColor:'#173d4f',leader:false,labelBox:true,labelMode:'value',labelFont:fonts[0],labelSize:11,labelBold:false,labelItalic:false}))
 });
 const str=(x,n=100)=>typeof x==='string'&&x.length<=n&&!/[\x00-\x1f\x7f]/.test(x);
 const check=value=>{if(!value)throw Error(t('图形样式不合法。请检查输入。','Invalid graph options. Check the values.'));};
 const select={diagram:['line','columns','pie'],stacking:['none','side','stacked','percent'],position:['top','bottom','left','right'],dash:['solid','dash','dot','dashdot','none'],
   marker:['auto','none','circle','square','diamond','triangle','cross','down','times','ring'],fill:['none','auto','tint','stripes','dots','horiz','vert','grid','diag'],
   labelMode:['value','x','xy','series','seriesValue','index'],clockFormat:['auto','time','dateTime','date','step'],
   precision:['auto','0','1','2','3','4','5','6','scientific']};
 const limits={pieAngle:[0,360],width:[.4,10],radius:[1,10],labelSize:[8,20],titleSize:[10,28],legendSize:[8,20],size:[8,19],nodeSize:[8,21],
    depth:[0,100],symbol:[0,100],arrows:[0,100]};
 function validate(obj){
   function copy(from,template){
      if(Array.isArray(template)){check(Array.isArray(from)&&from.length===template.length);return template.map((v,i)=>copy(from[i],v));}
      check(!!from&&typeof from==='object'&&!Array.isArray(from));
      const out={};
      for(const k of Object.keys(template)){
        const initial=template[k],v=!Object.hasOwn(from,k)&&optionalStyle.has(k)?initial:from[k];
        if(typeof initial==='object')out[k]=copy(v,initial);
        else{
           if(typeof initial==='boolean')check(typeof v==='boolean');
           else if(typeof initial==='number')check(Number.isFinite(v)&&v>=limits[k][0]&&v<=limits[k][1]);
           else if(initial.startsWith('#'))check(typeof v==='string'&&/^#[0-9a-f]{6}$/i.test(v));
           else if(fonts.includes(initial))check(fonts.includes(v));
           else if(Object.hasOwn(select,k))check(select[k].includes(v));
           else if(['min','max','step'].includes(k))check(v===''||Number.isFinite(v)&&Math.abs(v)<1e36&&(k!=='step'||v>=0));
           else check(str(v));
           out[k]=v;
        }
      }
      return out;
   }
   const s=copy(obj,fresh());
   for(const a of s.axes)if(a.min!==''&&a.max!==''&&!(a.min<a.max))
     throw Error(t('轴下限必须小于上限。','Axis minimum must be lower than maximum.'));
   return s;
 }
 function exportStyles(m){
   return Object.entries(defaults.get(m)||{}).map(([name,item])=>[name,validate(item)]);
 }
 function readStyles(rows){
   const obj={};
   check(Array.isArray(rows)&&rows.length<=4);
   for(const row of rows){
     check(Array.isArray(row)&&row.length===2&&['profile','line','freq','scatter'].includes(row[0]));
     check(!Object.hasOwn(obj,row[0]));
     const value=validate(row[1]);
     value.title='';
     value.axes.forEach(x=>{x.name='';x.min=x.max=x.step=''});
     value.lines.forEach(x=>{x.name='';x.hide=false});
     obj[row[0]]=value;
   }
   return obj;
 }
 function initial(m,pane){
   const d=defaults.get(m)?.[pane];return d?validate(d):fresh()
 }
 function scale(a,base){
   const lo=a.min===''?base[0]:a.min,hi=a.max===''?base[1]:a.max;
   if(!(lo<hi&&Number.isFinite(hi-lo)))throw Error(t('轴下限须小于上限，或恢复自动范围。','Minimum must be below maximum. Try automatic bounds.'));
   if(a.step&&((hi-lo)/a.step>100||lo+a.step===lo))throw Error(t('轴刻度过密，请加大间隔。','Use a larger tick increment.'));
   return a.invert?[hi,lo]:[lo,hi];
 }
 function ticks(a,range,n){
   const [l,r]=range;
   if(!a.step)return Array.from({length:n+1},(_,j)=>l+(r-l)*j/n);
   const low=Math.min(l,r),high=Math.max(l,r);
   const out=Array.from({length:Math.min(101,Math.floor((high-low)/a.step+1e-9)+1)},(_,j)=>low+j*a.step);
   return a.invert?out.reverse():out;
 }
 function tick(a,v,base=()=>String(+v.toPrecision(4))){
   return a.precision==='auto'?base(v):a.precision==='scientific'?v.toExponential(2):v.toFixed(+a.precision)
 }
 function editor({m,pane,style,series,bounds,change}){
   if(document.getElementById('f7appearance'))return;
   const profile=pane==='profile',isTime=pane==='line',dual=series.some(s=>s.right);
   const d=document.createElement('dialog');d.id='f7appearance';d.className='f7fig';
   let s=validate(style);
   const F=(k,text,type='text',values=[],labels=[])=>'<label class="'+(type==='checkbox'?'fgcheck':'')+'">'+h(text)+
       (type==='select'?'<select data-k="'+k+'">'+values.map((v,i)=>'<option value="'+h(v)+'">'+h(labels[i]||v)+'</option>').join('')+'</select>':
       '<input type="'+type+'" data-k="'+k+'" '+(type==='number'?'step="any" ':type==='text'?'maxlength="100" ':'')+
        (limits[k]?'min="'+limits[k][0]+'" max="'+limits[k][1]+'"':'')+'>')+'</label>';
   const pick=(k,title,items)=>F(k,title,'select',select[k],items);
   const num=(k,title)=>F(k,title,'number'),font=(k,title)=>F(k,title,'select',fonts);
   const col=(k,title)=>F(k,title,'color'),ck=(k,title)=>F(k,title,'checkbox');
   const emph=(b,i)=>ck(b,t('粗体','Bold'))+ck(i,t('斜体','Italic'));
   const axisExtents=Array.from({length:3},(_,j)=>{
     let min=Infinity,max=-Infinity;
     for(const item of series){
       if(j&&!!item.right!==(j===2))continue;
       for(const [x,y] of item.data)if(Number.isFinite(x)&&Number.isFinite(y)){
         const v=j?y:x;min=Math.min(min,v);max=Math.max(max,v);
       }
     }
     return min<=max?[min,max]:[];
   });
   const general=()=>F('title',t('主标题','Title'))+font('titleFont',t('标题字体','Title font'))+num('titleSize',t('标题字号','Title size'))+
     col('titleInk',t('标题颜色','Title colour'))+emph('titleBold','titleItalic')+col('panel',t('面板','Panel'))+col('background',t('绘图区起色','Plot start'))+col('gradient',t('绘图区终色','Plot end'))+
     (profile?col('pipe',t('管道内部','Pipe interior'))+col('water',t('水位与填色','Water'))+ck('pipesOnly',t('只绘管道与管内水位','Conduits only')):
       ck('raised',t('显示立体效果','View in 3D'))+num('depth',t('立体深度 %','3D depth %'))+'<p>'+t('立体厚度仅供显示，数值以正面的真实坐标为准。','Depth is visual only. Read values on the front axes.')+'</p>');
   const legend=()=>ck('legend',t('显示图例','Show legend'))+pick('position',t('位置','Position'),[t('上','Top'),t('下','Bottom'),t('左','Left'),t('右','Right')])+
     col('legendColor',t('底色','Background'))+ck('transparent',t('透明背景','Transparent'))+ck('legendFrame',t('边框','Frame'))+
     ck('legendShadow',t('阴影','Shadow'))+ck('legendChecks',t('可勾选序列','Visibility boxes'))+
     font('legendFont',t('图例字体','Legend font'))+col('legendInk',t('图例文字色','Legend ink'))+emph('legendBold','legendItalic')+num('legendSize',t('图例字号','Legend size'))+num('symbol',t('图例符号宽度 %','Symbol width %'));
   const nodes=()=>ck('labelsTop',t('上轴标编号','Top-axis IDs'))+ck('labelsPlot',t('井顶标编号','IDs on profile'))+
     num('arrows',t('引线长度 px','Leader px'))+num('nodeSize',t('编号字号','Label size'))+
     '<p>'+t('过密时抽取可读标注。井底、井顶和节点水头以表格数值为准。','Crowded labels are thinned. Check invert, rim and head values in the table.')+'</p>';
   const indexer=(key,items)=>'<label class="fgspan">'+key+'<select data-index>'+items.map((v,i)=>'<option value="'+i+'">'+h(v)+'</option>').join('')+'</select></label>';
   const graphBounds=()=>isTime&&s.diagram==='columns'&&!incompatible(series,s)?columns(series,s,bounds).bounds:bounds;
   const axisForm=(j)=>indexer(t('当前轴','Axis'),[t('底轴','Bottom'),t('左轴','Left'),...(dual?[t('右轴','Right')]:[])])+
     F('name',t('轴标题','Axis title'))+font('font',t('字体','Font'))+num('size',t('字号','Type size'))+emph('bold','italic')+col('ink',t('文字颜色','Text colour'))+ck('grid',t('网格','Grid'))+
     (j?ck('invert',t('倒置','Invert')):'')+num('min',t('下限','Minimum'))+num('max',t('上限','Maximum'))+num('step',t('主刻度间隔','Increment'))+
     (isTime&&!j?pick('clockFormat',t('时间格式','Time format'),[t('自动','Auto'),'hh:mm:ss','MM-DD hh:mm:ss','YYYY-MM-DD',t('保存步序号','Saved step')]):pick('precision',t('小数位','Decimal places'),[t('自动','Auto'),'0','1','2','3','4','5','6',t('科学计数法','Scientific')]))+
     '<p data-extrema>'+t('数据最小值与最大值 ','Data min and max ')+h(axisExtents[j].join(' … ')||'—')+'<br>'+t('自动范围 ','Auto bounds ')+h(graphBounds()[j].map(x=>+x.toPrecision(6)).join(' … '))+
     (!j&&isTime?t('。横轴以选中时段首点为 0，单位是报告步。',' · Saved steps from range start, starting at 0.'):'')+'</p>'+
     '<button type="button" data-auto>'+t('恢复自动范围','Auto scale')+'</button>';
   const shapeForm=()=>!isTime?'':'<div class="fgspan fgshape7">'+
      pick('diagram',t('时序图形','Time series'),[t('过程线','Lines'),t('柱图','Columns'),t('保存时刻占比 · 扩展','Pie at saved time · extension')])+
      pick('stacking',t('堆叠方式','Stacking'),[t('无 · 重叠','None'),t('并列','Side'),t('堆叠','Stacked'),t('百分比堆叠','Stacked 100%')])+
      num('pieAngle',t('旋转角度 °','Rotation °'))+ck('pieCircle',t('正圆','Circular'))+ck('piePattern',t('使用纹理','Use patterns'))+
      '<p data-hint></p></div>';
   const syncMode=()=>{
     const form=get('.fgshape7');if(!form)return;
     const pie=s.diagram==='pie',bars=s.diagram==='columns';
     for(const el of form.querySelectorAll('[data-k]')){
       const key=el.dataset.k;
       el.closest('label').style.display=(key.startsWith('pie')?!pie:key==='stacking'?pie:false)?'none':'';
       if(key==='diagram'||key==='stacking')el.value=s[key];
     }
     form.querySelector('[data-hint]').textContent=pie?
      t('选取同类对象的同一变量。按所选时刻的可见值计算，占比不代表全场。负值、缺值或总和为零时不绘图。','Select one variable at distinct objects. Shares use visible readings at one saved time. No pie for gaps, negative values or a zero sum.'):
      bars?t('按保存点绘柱，填色和图案跟随各序列。普通堆叠将正负分开，百分比跳过负值、缺值或总和为零的时刻。','One group per saved instant. Stacks split positive and negative values. Percent omits negatives, gaps and zero totals.'):
      t('切换堆叠会显示柱图。时序图形和堆叠作用于整图。','Changing stacking switches to columns. Shape and stacking apply to the whole chart.');
     for(const k of ['markerVisible','marker','markerColor','radius','lineVisible','dash','width','color','labelMode','labelBox','leader','labelFont','labelSize','labelBold','labelItalic','showValues','labelColor','fill']){
       const control=get('[data-k="'+k+'"]');
       if(control&&!control.disabled)control.closest('label').style.display=(pie||bars&&(!/^(?:label|show|fill)/.test(k)||k==='labelMode'))?'none':'';
     }
     const advice=get('[data-linehint]');if(advice)advice.hidden=pie||bars;
     if(pie||bars){
       const main=get('[data-k=fillColor]').closest('label');
       main.title=t('按系列选色。小柱不标字，用游标核对。','Choose a colour per series. Read small columns with the cursor.');
     }
   };
   const lineForm=j=>shapeForm()+indexer(t('数据系列','Series'),series.map(x=>x.name))+F('name',t('图例文字','Legend title'))+
     ck('hide',t('隐藏本序列','Hide this series'))+ck('lineVisible',t('显示线条','Line visible'))+col('color',t('线色','Line colour'))+
     pick('dash',t('线型','Line style'),[t('实线','Solid'),t('虚线','Dashed'),t('点线','Dotted'),t('点划线','Dash dot'),t('无线','None')])+num('width',t('线宽','Width'))+
     ck('markerVisible',t('允许点标记','Enable markers'))+pick('marker',t('标记样式','Marker style'),[t('自动','Auto'),t('无','None'),t('圆','Circle'),t('方','Square'),t('菱形','Diamond'),t('三角','Triangle'),t('十字','Cross'),t('倒三角','Down triangle'),t('叉号','X'),t('空心圈','Ring')])+
     col('markerColor',t('点颜色','Marker colour'))+num('radius',t('点半径','Radius'))+
     pick('fill',t('曲线下面积','Area fill'),[t('无','None'),t('自动','Auto'),t('色块','Tint'),t('斜线','Stripe'),t('网点','Dots'),t('横纹','Horizontal'),t('直纹','Vertical'),t('网格','Grid'),t('交叉斜线','Crosshatch')])+
     col('fillColor',t('填色','Fill colour'))+ck('showValues',t('显示数值','Label samples'))+col('labelColor',t('数值颜色','Label colour'))+
     pick('labelMode',t('标注内容','Label format'),[t('数值','Value'),t('横坐标','X'),t('横坐标和数值','X and value'),t('序列名','Series'),t('序列名和数值','Series and value'),t('序号','Index')])+
      font('labelFont',t('标注字体','Label font'))+num('labelSize',t('标注字号','Label size'))+emph('labelBold','labelItalic')+
      ck('labelBox',t('数值白底','White backing'))+ck('leader',t('数值引线','Leaders'))+
     '<p data-linehint>'+t('自动模式会隐藏长序列的点标记，可指定样式强制显示。散点与观测只绘点，不连线或填面。密集标注抽稀。','Choose a marker style to override Auto on long series. Scatter and observations remain discrete. Dense labels are thinned.')+'</p>';
   const tabs=[[t('常规','General'),general],[t('坐标轴','Axes'),axisForm],...(profile?[[t('节点标注','Node labels'),nodes]]:[[t('图例','Legend'),legend],[t('样式','Styles'),lineForm]])];
   d.innerHTML='<header>'+t('图表定制','Chart options')+'</header><nav>'+tabs.map(([x],i)=>'<button data-tab="'+i+'">'+x+'</button>').join('')+'</nav>'+
     '<main></main><section role="alert"></section><footer><label><input type="checkbox" data-default>'+t('新图沿用样式，文字与范围除外','Reuse style, excluding labels and bounds')+'</label>'+
     '<button data-reset>'+t('恢复初始值','Reset')+'</button><button data-cancel>'+t('取消','Cancel')+'</button><button data-ok class="fgok">'+t('应用','Apply')+'</button></footer>';
   document.body.append(d);
   const get=k=>d.querySelector(k),bad=msg=>get('section').textContent=msg||'';
   function choose(i,j=0){
     const target=i===1?s.axes[j]:i===3?s.lines[j]:s;
     d.querySelectorAll('[data-tab]').forEach(el=>el.setAttribute('aria-pressed',String(+el.dataset.tab===i)));
     get('main').innerHTML=tabs[i][1](j);get('main').scrollTop=0;
     if(get('[data-index]')){const combo=get('[data-index]');combo.value=j;combo.onchange=()=>choose(i,+combo.value)}
     for(const el of d.querySelectorAll('[data-k]')){
       const k=el.dataset.k;
       const owner=el.closest('.fgshape7')?s:target;
        if(el.type==='checkbox')el.checked=owner[k];else el.value=owner[k];
        if(k==='pieAngle')el.step='10';
       if(i===3&&series[j].style==='point'){
         if(['color','width','dash','fill','fillColor','lineVisible','markerVisible'].includes(k)){
           el.disabled=true;
           el.closest('label').hidden=true;
           el.closest('label').style.display='none';
         }
         if(k==='marker'){el.querySelector('[value=none]').disabled=true;if(el.value==='none')el.value='circle'}
       }
       el.oninput=el.onchange=()=>{
         bad('');owner[k]=el.type==='checkbox'?el.checked:el.type==='number'&&el.value!==''?+el.value:el.value;
          if(k==='stacking'||k==='diagram'){
            if(k==='stacking')s.diagram='columns';
            s.axes.forEach(a=>{a.name='';a.min=a.max=a.step=''});
            syncMode();
          }
       };
     }
     syncMode();
      if(get('[data-auto]'))get('[data-auto]').onclick=()=>{target.min=target.max=target.step='';bad('');choose(i,j)};
   }
   get('[data-reset]').onclick=()=>{s=fresh();choose(0);bad('')};
   get('[data-cancel]').onclick=()=>d.close();
   get('[data-ok]').onclick=()=>{
     try{
       const out=validate(s);
       if(isTime&&out.diagram!=='line'){
         const warning=incompatible(series,out);
         if(warning)throw Error(warning);
       }
       
       const plotBounds=isTime&&out.diagram==='columns'?columns(series,out,bounds).bounds:bounds;
       for(let i=0;i<(dual?3:2);i++){
         scale(out.axes[i],plotBounds[i]);
         if(isTime&&!i&&['min','max','step'].some(k=>out.axes[i][k]!==''&&!Number.isInteger(out.axes[i][k])))
           throw Error(t('时间轴使用整数报告步。','Use whole saved steps for the time axis.'));
       }
       if(!profile&&series.every((x,i)=>out.lines[i].hide))throw Error(t('请至少保留一条可见序列。','Leave at least one series visible.'));
       if(!profile&&(!isTime||out.diagram==='line'))for(let i=0;i<series.length;i++){
          const item=out.lines[i];
          if(series[i].style!=='point'&&!item.hide&&(!item.lineVisible||item.dash==='none')&&(!item.markerVisible||item.marker==='none'))
            throw Error(t('关闭线条后请保留可见点标记，或隐藏整个序列。','Keep markers visible when lines are off, or hide this series.'));
       }
       if(get('[data-default]').checked){
          if(!defaults.has(m))defaults.set(m,{});
          const stored=validate(out);
          // A default is a style, never a label implying the wrong quantity or a set of omitted series.
          stored.title='';stored.axes.forEach(a=>{a.name='';a.min=a.max=a.step=''});
          stored.lines.forEach(v=>{v.name='';v.hide=false});
          defaults.get(m)[pane]=stored;
       }
       change(out);d.close();
     }catch(e){bad(e.message)}
   };
   for(const tab of d.querySelectorAll('[data-tab]'))tab.onclick=()=>choose(+tab.dataset.tab);
   d.addEventListener('keydown',e=>e.stopPropagation());d.onclose=()=>d.remove();choose(0);d.showModal();
 }

 let next=0;
 const svgText=(x,y,text,anchor='middle',color='#536f81',font='Segoe UI',size=11,attrs='')=>
   '<text x="'+x+'" y="'+y+'" fill="'+color+'" font-family="'+font+',Microsoft YaHei UI,sans-serif" font-size="'+size+'" text-anchor="'+anchor+'" '+attrs+'>'+h(text)+'</text>';
 const emphasis=(b,i)=>(b?' font-weight="700"':'')+(i?' font-style="italic"':'');
 const point=(style,x,y,k,idx)=>{
    const r=style.radius,c=style.markerColor;
    const attr=' fill="'+c+'" data-point7="'+idx+'" opacity=".78"';
    switch(k){
      case 'square':return '<rect x="'+(x-r)+'" y="'+(y-r)+'" width="'+2*r+'" height="'+2*r+'"'+attr+'/>';
      case 'triangle':return '<path d="M'+x+' '+(y-r)+'l'+r+' '+2*r+'h-'+2*r+'Z"'+attr+'/>';
      case 'diamond':return '<path d="M'+x+' '+(y-r)+'l'+r+' '+r+' -'+r+' '+r+' -'+r+' -'+r+'Z"'+attr+'/>';
      case 'cross':return '<path d="M'+(x-r)+' '+y+'h'+2*r+'M'+x+' '+(y-r)+'v'+2*r+'" stroke="'+c+'" stroke-width="2"'+attr+'/>';
      case 'times':return '<path d="M'+(x-r)+' '+(y-r)+'l'+2*r+' '+2*r+'M'+(x+r)+' '+(y-r)+'l-'+2*r+' '+2*r+'" stroke="'+c+'" stroke-width="2"'+attr+'/>';
      case 'down':return '<path d="M'+x+' '+(y+r)+'l'+r+' -'+2*r+'h-'+2*r+'Z"'+attr+'/>';
      case 'ring':return '<circle cx="'+x+'" cy="'+y+'" r="'+r+'" fill="none" stroke="'+c+'" stroke-width="1.7" data-point7="'+idx+'"/>';
      case 'none':return '';
      default:return '<circle cx="'+x+'" cy="'+y+'" r="'+r+'"'+attr+'/>';
    }
 };
  // Column and pie diagrams use saved, synchronous readings before any screen
 // decimation. Missing samples are never converted to zero. Preserve row order.
 const flt=x=>Number.isFinite(x)?String(+x.toPrecision(6)):'—';
 const shown=(series,s)=>series.map((_,i)=>i).filter(i=>!s.lines[i].hide);
 const stackName=k=>({
    none:t('重叠柱','Overlaid columns'),side:t('并列柱','Side by side'),
    stacked:t('正负分开堆叠','Diverging stacks'),percent:t('百分比堆叠','Stacked 100%')
 })[k];
 function incompatible(series,s){
   if(series.some(a=>a.style==='point'))return t('保留实测时请使用过程线。画柱图或饼图前先移除实测对照。','Keep observations on a line plot. Detach observations before selecting columns or a pie.');
   if(!series.length||series.some(a=>a.unit!==series[0].unit||a.right!==series[0].right))
     return t('请选择同单位、同侧纵轴的模拟序列。','Use simulated series with the same unit and Y axis.');
   const total=s.diagram==='pie'||s.stacking==='stacked'||s.stacking==='percent';
   if(total&&new Set(series.map(a=>JSON.stringify([a.kind,a.id,a.variable]))).size!==series.length)
     return t('请移除重复序列，避免重复计算占比或总量。','Remove duplicates before summing or computing shares.');
   if(s.diagram==='pie'&&(series.length<2||series.some(a=>a.kind!==series[0].kind||a.variable!==series[0].variable)))
     return t('饼图需要同类不同对象的同一变量。可试汇水区 S1 和 S2 的地表径流量。','A pie needs one variable at distinct objects of the same type. Try runoff from S1 and S2.');
   if(!shown(series,s).length)return t('至少保留一条可见序列。','Keep a visible series.');
   return '';
 }
 function composition(series,s,index,ids=shown(series,s)){
   const values=ids.map(i=>series[i].data[index]?.[1]),share=s.diagram==='pie'||s.stacking==='percent';
   if(index<0||index>=series[0].data.length)return {values,error:t('超出所选时段','Outside selected dates')};
   let pos=0,neg=0;
   for(const v of values){
     if(!Number.isFinite(v))return {values,error:t('缺少读数','Missing reading')};
     if(v<0)neg+=v;else pos+=v;
   }
   if(!Number.isFinite(pos)||!Number.isFinite(neg))return {values,error:t('超出范围','Outside numeric range')};
   if(share&&neg<0)return {values,error:t('有负值，不能计算占比','Negative reading, shares unavailable')};
   if(share&&!pos)return {values,error:t('总和为零，不能计算占比','Zero total, shares unavailable')};
   return {values,pos,neg,parts:share?values.map(v=>v/pos*100):values};
 }
 function compositionRows(series,s,index,date){
   const err=incompatible(series,s);
   if(err)return [[t('未绘图','No chart')],[err]];
   const ids=shown(series,s),pie=s.diagram==='pie',pc=pie||s.stacking==='percent',stack=s.stacking==='stacked'&&!pie;
   const key=pie?t('可见序列占比','Share of visible series'):stackName(s.stacking),u=series[0].unit;
   const header=[t('时刻','Time'),...ids.map(i=>series[i].name)];
   if(pc)header.push(t('可见总和','Visible sum')+' ('+u+')',...ids.map(i=>series[i].name+' · %'));
   else if(stack)header.push(t('正值合计','Positive sum')+' ('+u+')',t('负值合计','Negative sum')+' ('+u+')');
   header.push(key+' · '+t('说明','Note'));
   const result=[header],length=pie?1:series[0].data.length;
   for(let j=0;j<length;j++){
     const n=pie?index:j,r=composition(series,s,n,ids),row=[date(n),...r.values];
     if(pc)row.push(r.pos??null,...(r.parts||ids.map(()=>null)));
     else if(stack)row.push(r.pos??null,r.neg??null);
     row.push(r.error||'');result.push(row);
   }
   return result;
 }
 function columns(series,s,raw){
   const ids=shown(series,s),n=series[0].data.length,percent=s.stacking==='percent',stack=percent||s.stacking==='stacked';
   const bounds=raw.map(pair=>pair.slice()),axis=series[0].right?2:1;
   const invalid=new Map();
   let hi=0,lo=0,bad=0;
   for(let i=0;i<n;i++){
     const r=composition(series,s,i,ids);
     if(r.error){
       bad++;invalid.set(r.error,(invalid.get(r.error)||0)+1);
       if(stack)continue;
     }
     if(stack){lo=Math.min(lo,r.neg);hi=Math.max(hi,r.pos)}
     else for(const v of r.values)if(Number.isFinite(v)){lo=Math.min(lo,v);hi=Math.max(hi,v)}
   }
   bounds[axis]=percent?[0,100]:lo===0&&hi===0?[0,1]:[lo*1.06,hi*1.06];
   return {bounds,axis,ids,n,stack,percent,bad,invalid};
 }
 const tex=(i,color,pattern,id,copy=false)=>{
   const base=copy?['stripes','horiz','dots','vert','grid','diag'][i%6]:pattern;
   const lines={stripes:'M0 7L7 0',horiz:'M0 3.5H7',vert:'M3.5 0V7',grid:'M0 3.5H7M3.5 0V7',diag:'M0 7L7 0M0 0L7 7'};
   if(!Object.hasOwn(lines,base)&&base!=='dots')return [color,''];
   const ink=copy?'#ffffff':color;
   const brush=base==='dots'?'<circle cx="2" cy="2" r="1.35" fill="'+ink+'"/>':
     '<path d="'+lines[base]+'" stroke="'+ink+'" stroke-width="1.2"/>';
   return ['url(#'+id+')','<pattern id="'+id+'" patternUnits="userSpaceOnUse" width="7" height="7"><rect width="7" height="7" fill="'+color+'" fill-opacity="'+(copy?'1':'.16')+'"/>'+brush+'</pattern>'];
 };
 function plotColumns({series,s,id,plan,Y,X,range,stamp,R,L,B,T,stroke,names}){
   const {bounds,axis,ids,n,stack,percent,bad,invalid}=plan;
   const side=s.stacking==='side',right=axis===2,opacity=s.stacking==='none'&&ids.length>1?.55:1;
   const pitch=Math.min(95,(X(1)-X(0))*.83),bar=pitch/(side?ids.length:1);
   let shape='',defs='',caption=stackName(s.stacking);
   if(stack)caption+=' · '+t('只合计可见序列，非全场统计','Visible series only, not a site total');
   const first=Math.max(0,Math.ceil(range[0][0])),last=Math.min(n-1,Math.floor(range[0][1]));
   const dense=(last-first+1)*ids.length>14000;
   if(dense)caption=t('缩短时段或按 Shift 框选放大以绘柱','Shorten the time range or Shift-drag to zoom in');
   else if(bad)caption+=' · '+[...invalid].map(([msg,k])=>msg+' × '+k).join('  ');
   const active=ids.map(i=>{
     const v=s.lines[i],ink=v.fillColor,[paint,p]=tex(i,ink,v.fill,id+'bar'+i);
     defs+=p;return {v,ink,paint,label:-Infinity};
   });
   const zero=Y(0,right);
   if(zero>=T&&zero<=B)shape+=stroke('M'+L+' '+zero+'H'+R,'#859da6');
   if(!dense)for(let j=first;j<=last;j++){
     const row=composition(series,s,j,ids),x=X(j);
     if(row.error&&stack){
       shape+='<path data-omitted7="'+j+'" d="M'+(x-2)+' '+(B-5)+'l4 4m-4 0l4 -4" stroke="#b6662d"><title>'+h(row.error)+'</title></path>';
       continue;
     }
     let pos=0,neg=0;
     for(let k=0;k<ids.length;k++){
       const i=ids[k],{v,ink,paint}=active[k],raw=row.values[k],value=percent?row.parts[k]:raw;
       if(!Number.isFinite(value)||!value)continue;
       const a=stack?(value<0?neg:pos):0,b=a+value;
       if(value<0)neg=b;else pos=b;
       const y0=Y(a,right),y1=Y(b,right),left=x-pitch/2+(side?k*bar:0);
       const y=Math.min(y0,y1),height=Math.abs(y1-y0),width=bar*(side?.94:1);
       const label=flt(raw)+' '+series[i].unit+(percent?' · '+flt(value)+'%':'');
       shape+='<rect data-bar7="'+i+'" data-index7="'+j+'" data-low7="'+a+'" data-high7="'+b+'" x="'+left+'" y="'+y+'" width="'+width+'" height="'+height+'" fill="'+paint+'" opacity="'+opacity+'"><title>'+h(stamp(j)+' · '+names[i]+' · '+label)+'</title></rect>';
       if(v.showValues&&height>v.labelSize+5&&left>active[k].label&&width>v.labelSize*3){
         const text=percent?tick(s.axes[axis],value)+'%':tick(s.axes[axis],raw);
         shape+=svgText(left+width/2,y+height/2+v.labelSize*.33,text,'middle',v.labelColor,v.labelFont,v.labelSize,emphasis(v.labelBold,v.labelItalic)+(v.labelBox?' paint-order="stroke" stroke="#fff" stroke-width="3"':''));
         active[k].label=left+v.labelSize*text.length*.7;
       }
     }
   }
   return {shape,defs,caption};
 }
 function fitLabel(text,w,n=12){return Array.from(text).reduce((sum,c)=>sum+(c.codePointAt(0)>255?1:.62)*n,0)>w?' textLength="'+Math.max(8,w)+'" lengthAdjust="spacingAndGlyphs"':''}
 function paintPie({W,H,s,canvas,series,names,inks,id,position,date,warning}){
    const ids=shown(series,s),r=warning?{error:warning}:composition(series,s,position,ids);
    const unit=series[0].unit;
    let body='<rect width="'+W+'" height="'+H+'" fill="'+s.panel+'"/>',defs='';
    const title=s.title||(s.diagram==='pie'?t('可见序列占比','Visible shares'):t('柱图','Columns'));
    body+=svgText(12,s.titleSize+4,title,'start',s.titleInk,s.titleFont,s.titleSize,emphasis(s.titleBold,s.titleItalic)+fitLabel(title,W-24,s.titleSize));
    const desc=date(position)+(r.error?'':('   ·   '+t('所选合计 ','Selected total ')+flt(r.pos)+' '+unit));
    body+=svgText(12,s.titleSize+24,desc,'start','#37586e',fonts[0],12,fitLabel(desc,W-24));
    if(r.error)body+=svgText(W*.5,H*.6,r.error,'middle','#a64522',fonts[0],13,'data-reason7="true"'+fitLabel(r.error,W-22,13));
    else{
      const top=s.titleSize+31,space=H-top-12;
      const cx=W*.223,cy=top+space*.5,rx=Math.max(12,Math.min(W*.19,s.pieCircle?space*.45:W*.19)),ry=s.pieCircle?rx:space*.445;
      const left=W*.455,dx=Math.min(26,space/Math.max(ids.length,1));
      let angle=(s.pieAngle-90)*Math.PI/180;
      const xy=a=>[cx+rx*Math.cos(a),cy+ry*Math.sin(a)].join(' ');
      for(let j=0;j<ids.length;j++){
        const i=ids[j],percent=r.parts[j],ink=inks[i];
        const [color,p]=tex(i,ink,'solid',id+'pie'+i,s.piePattern);
        defs+=p;
        const stop=angle+percent*Math.PI/50;
        const title=names[i]+' · '+flt(r.values[j])+' '+unit+' · '+flt(percent)+'%';
        if(percent>0){
          const arc='M'+cx+' '+cy+'L'+xy(angle)+' A'+rx+' '+ry+' 0 0 1 '+xy((angle+stop)/2)+' A'+rx+' '+ry+' 0 0 1 '+xy(stop)+'Z';
          body+='<path data-slice7="'+i+'" data-share7="'+percent+'" d="'+arc+'" fill="'+color+'" stroke="#fff" stroke-width="1"><title>'+h(title)+'</title></path>';
        }
        angle=stop;
        const y=cy+dx*(j-(ids.length-1)/2),size=Math.min(13,Math.max(9,dx*.72));
        body+='<rect x="'+left+'" y="'+(y-5)+'" rx="2" width="11" height="11" fill="'+color+'"/>';
        const pct=percent>0&&percent<.005?'<0.01%':percent.toFixed(2)+'%';
        body+=svgText(left+18,y+size*.34,names[i]+'  '+flt(r.values[j]),'start','#244858',fonts[0],size,fitLabel(names[i]+'  '+flt(r.values[j]),W-left-96,size));
        body+=svgText(W-10,y+size*.34,pct,'end','#163e52',fonts[0],size,'font-weight="700"');
      }
    }
    canvas.onpointerdown=canvas.onpointerup=canvas.onpointermove=canvas.onpointerleave=canvas.onpointercancel=canvas.ondblclick=null;
    canvas.title=date(position);
    canvas.innerHTML='<svg data-fg7="true" data-pie7="'+s.diagram+'" xmlns="http://www.w3.org/2000/svg" width="'+W+'" height="'+H+'" viewBox="0 0 '+W+' '+H+'"><defs>'+defs+'</defs>'+body+'</svg>';
    const svg=canvas.firstChild;
    svg.fg7={style:s,names,inks,profile:false};
 }

 function render({canvas,line,style:s,series,pane,bounds,xLabel,yLabel,y2,xFormat,manual,tooltip,redraw,position=0,date}){
   const W=Math.max(240,canvas.clientWidth),H=Math.max(170,canvas.clientHeight);
   const special=pane==='line'&&s.diagram!=='line',warning=special?incompatible(series,s):'';
   const plan=special&&!warning&&s.diagram==='columns'?columns(series,s,bounds):null;
   if(plan){
     bounds=plan.bounds;
     if(plan.percent){if(plan.axis===2)y2='%';else yLabel='%'}
   }
   const id='fsg'+(++next),profile=pane==='profile',a=s.axes;
   const range=a.map((q,i)=>{
      try{return scale(q,bounds[i])}
      catch{q.min=q.max=q.step='';return scale(q,bounds[i])}
   });
   if(plan&&plan.n>1){range[0][0]-=.5;range[0][1]+=.5}
   const extrusion=!special&&!profile&&s.raised?Math.min(W/5,H/4,17)*s.depth/100:0;
   const L=68,T=26+extrusion+(plan?17:0)+(s.title?s.titleSize+8:0)+(profile&&s.labelsTop?s.nodeSize+8:0),R=W-(y2?72:38)-extrusion,B=H-43;
   const X=x=>L+(R-L)*(x-range[0][0])/(range[0][1]-range[0][0]);
   const Y=(v,right=false)=>{const [lo,hi]=range[right?2:1];return B-(B-T)*(v-lo)/(hi-lo)};
   const at=x=>range[0][0]+(x-L)/(R-L)*(range[0][1]-range[0][0]);
   const clip=id+'clip',shade=id+'shade',stroke=(d,c,w=1,extra='')=>'<path fill="none" d="'+d+'" stroke="'+c+'" stroke-width="'+w+'" '+extra+'/>';
   let defs='<clipPath id="'+clip+'"><rect x="'+L+'" y="'+T+'" width="'+(R-L)+'" height="'+(B-T)+'"/></clipPath>'+
     '<linearGradient id="'+shade+'" x1="0" x2="0" y1="0" y2="1"><stop stop-color="'+s.background+'"/><stop offset="1" stop-color="'+s.gradient+'"/></linearGradient>';
   const text=(i,x,y,v,anchor='middle',attrs='')=>svgText(x,y,v,anchor,a[i].ink,a[i].font,a[i].size,attrs+emphasis(a[i].bold,a[i].italic));
   let base='<rect width="'+W+'" height="'+H+'" fill="'+s.panel+'"/>';
   if(s.title){
     const fit=Array.from(s.title).reduce((n,c)=>n+(c.codePointAt(0)>255?1:.58),0)*s.titleSize>W-20?' textLength="'+(W-20)+'" lengthAdjust="spacingAndGlyphs"':'';
     base+=svgText(W/2,s.titleSize+2,s.title,'middle',s.titleInk,s.titleFont,s.titleSize,emphasis(s.titleBold,s.titleItalic)+fit);
   }
   if(extrusion){
     const x=extrusion;
     base+='<g data-depth7="'+x+'" stroke="#9db6c4" stroke-width=".7">'+
       '<path fill="'+s.gradient+'" d="M'+L+' '+T+'l'+x+' -'+x+'H'+(R+x)+'l-'+x+' '+x+'Z"/>'+
       '<path fill="'+s.background+'" d="M'+R+' '+T+'l'+x+' -'+x+'V'+(B-x)+'l-'+x+' '+x+'Z"/>'+
       '<path fill="#17405c" opacity=".14" d="M'+R+' '+T+'l'+x+' -'+x+'V'+(B-x)+'l-'+x+' '+x+'Z"/></g>';
   }
   base+='<rect x="'+L+'" y="'+T+'" width="'+(R-L)+'" height="'+(B-T)+'" fill="url(#'+shade+')" stroke="#c1d4db"/>';
   let front='';
   for(let j=1;j<=1+(y2?1:0);j++){
     if(j===1&&series.length&&series.every(v=>v.right))continue;
     const right=j===2,marks=ticks(a[j],range[j],Math.min(9,Math.max(2,Math.floor((B-T)/50))));
     for(const v of marks){
       const y=Y(v,right);
       if(a[j].grid)base+=stroke('M'+L+' '+y+'H'+R,'#dce6ec',1,'stroke-dasharray="4 4"');
       front+=text(j,right?R+6:L-6,y+4,tick(a[j],v),right?'start':'end');
     }
     front+=text(j,right?R:L,T-10-extrusion-(profile&&s.labelsTop?s.nodeSize+8:0),a[j].name||(right?y2:yLabel),right?'end':'start');
   }
   const marked=new Set();
   for(let v of ticks(a[0],plan&&plan.n>1?[range[0][0]+.5,range[0][1]-.5]:range[0],Math.max(1,Math.min(10,Math.floor((R-L)/(pane==='line'&&a[0].clockFormat==='dateTime'?150:106)))))){
     if(pane==='line')v=Math.round(v);
     if(marked.has(v)||X(v)<L-1||X(v)>R+1)continue;
     marked.add(v);
     if(a[0].grid)base+=stroke('M'+X(v)+' '+T+'V'+B,'#dce6ec',1,'stroke-dasharray="4 4"');
     const stamp=pane==='line'&&(v<bounds[0][0]||v>bounds[0][1])?'':tick(a[0],v,x=>xFormat(x,a[0].clockFormat));
     front+=text(0,X(v),B+17,stamp,X(v)>R-25?'end':X(v)<L+25?'start':'middle','data-x7="'+v+'"');
   }
   front+=text(0,(L+R)/2,H-3,a[0].name||xLabel,'middle','data-x-title7="1"');
   const names=series.map((v,i)=>{
     if(profile)return v.name;
     const mark=y2?(v.right?t('右 · ','R · '):t('左 · ','L · ')):'';
     const name=s.lines[i].name||v.name;
     return mark+(v.style==='point'&&pane==='line'&&name!==v.name?name+' · '+v.name:name);
   });
   const inks=series.map((v,i)=>special?s.lines[i].fillColor:profile?(series.length!==3||i?v.color:s.water):v.style==='point'?s.lines[i].markerColor:s.lines[i].color);
   const measure=document.createElement('canvas').getContext('2d');
   measure.font=(s.legendItalic?'italic ':'')+(s.legendBold?'bold ':'')+s.legendSize+'px "'+s.legendFont+'"';
   const symbolWidth=Math.max(1,Math.round(Math.max(1,...names.map(x=>measure.measureText(x).width))*s.symbol/100));
   const key=s.legend?names.map((name,i)=>'<span class="rs-key"><i class="rs-dot" style="width:'+symbolWidth+'px;background:'+inks[i]+'"></i>'+
     (s.legendChecks&&!profile?'<label><input type="checkbox" data-vis="'+i+'" '+(s.lines[i].hide?'':'checked')+'>'+h(name)+'</label>':(!profile&&s.lines[i].hide?'<s>'+h(name)+'</s>':h(name)))+'</span>').join(''):'';
   if(line.dataset.key!==key){line.innerHTML=key;line.dataset.key=key;}
   line.style.cssText='color:'+s.legendInk+';font-weight:'+(s.legendBold?'700':'400')+';font-style:'+(s.legendItalic?'italic':'normal')+';font-family:'+s.legendFont+',Microsoft YaHei UI;font-size:'+s.legendSize+'px;background:'+(s.transparent?'transparent':s.legendColor)+
      ';border:'+(s.legendFrame?'1px solid #bdcfd3':'0')+';box-shadow:'+(s.legendShadow?'2px 3px 4px #0002':'none')+';padding:3px 6px;overflow:auto;flex-shrink:1;max-height:30%';
   line.hidden=!s.legend;line.style.display=s.legend?'flex':'none';
   line.parentElement.dataset.fgLegend=s.legend?s.position:'top';
   line.onchange=e=>{
     const k=e.target.dataset.vis;if(k===undefined)return;
     s.lines[k].hide=!e.target.checked;
     if(series.every((_,i)=>s.lines[i].hide)){s.lines[k].hide=false;e.target.checked=true;return}
     redraw();
   };
   let shape='',labels='';
   if(special&&!plan)return paintPie({W,H,s,canvas,series,names,inks,id,position,date,warning});
   if(plan){
     const ink=plotColumns({series,s,id,plan,Y,X,range,stamp:date,R,L,B,T,stroke,names});
     shape=ink.shape;defs+=ink.defs;
     front+=svgText(9,14+(s.title?s.titleSize+8:0),ink.caption,'start',plan.bad?'#9c4a18':'#31556a',fonts[0],12,'data-stack7="'+s.stacking+'"'+fitLabel(ink.caption,W-20));
   }else if(manual){
     shape=manual({X,Y,L,T,R,B,txt:svgText,s,labels:(x,y,name)=>{
       if(x<L-.1||x>R+.1)return;
       const anchor=x<L+12?'start':x>R-12?'end':'middle';
       if(s.labelsTop)labels+=svgText(x,T-5,name,anchor,'#31556a',fonts[0],s.nodeSize);
       if(s.labelsPlot&&y>=T&&y<=B){
         const y0=Math.min(B-5,Math.max(T+s.nodeSize+3,y-10-s.arrows));
         if(s.arrows||y0>y)labels+=stroke('M'+x+' '+y+'V'+(y0+3),'#647f8e');
         labels+=svgText(x,y0,name,anchor,'#254454',fonts[0],s.nodeSize,'paint-order="stroke" stroke="white" stroke-width="3"');
       }
     }});
   }else for(let k=0;k<series.length;k++){
      const row=series[k],v=s.lines[k],pts=row.data,points=row.style==='point',axis=row.right?2:1;
      if(v.hide)continue;
      const stride=points&&pane==='line'?1:Math.max(1,Math.ceil(pts.length/(W*3)));
      let d='',markers='',values='',start=true,x0,x1,closed='',n=-Infinity;
      const drawLine=v.lineVisible&&v.dash!=='none';
      const marker=points&&['auto','none'].includes(v.marker)?'circle':!points&&!v.markerVisible?'none':
        v.marker==='auto'?(pts.length<=34||!drawLine?'circle':'none'):v.marker;
      const add=i=>{
        const [a0,a1]=pts[i];
        if(!Number.isFinite(a0)||!Number.isFinite(a1)){if(!start)closed+='L'+x1+' '+B+'H'+x0+'Z';start=true;return;}
        const x=+X(a0).toFixed(2),y=+Y(a1,row.right).toFixed(2);
        if(!points){
          if(start)x0=x;
          const seg=(start?'M':'L')+x+' '+y;
          x1=x;d+=seg;closed+=seg;start=false;
        }
        if(x<L-.1||x>R+.1||y<T-.1||y>B+.1)return;
        if(marker!=='none')markers+=point(v,x,y,marker,i);
        if(v.showValues&&x-n>Math.max(54,(R-L)/22)){
          const num=tick(a[axis],a1),xname=pane==='line'?xFormat(a0,a[0].clockFormat):tick(a[0],a0,xFormat);
          const cap={value:num,x:xname,xy:xname+' · '+num,series:names[k],seriesValue:names[k]+' · '+num,index:String(i+1)}[v.labelMode];
          const len=cap.length*v.labelSize*.6;
          n=x+Math.max(0,len-45);
          const gap=v.labelSize+4,yy=y-gap<T?y+gap+3:y-gap;
          if(v.leader)values+=stroke('M'+x+' '+y+'V'+(yy>y?yy-10:yy+2),v.labelColor);
          values+=svgText(x,yy,cap,x<L+len/2?'start':x>R-len/2?'end':'middle',v.labelColor,v.labelFont,v.labelSize,
               'data-sample-label="'+v.labelMode+'"'+emphasis(v.labelBold,v.labelItalic)+(v.labelBox?' paint-order="stroke" stroke="#fff" stroke-width="4"':''));
        }
      };
      for(let i=0;i<pts.length;i+=stride){
        if(stride===1||points){add(i);continue}
        let lo=i,hi=i,gap=false;const end=Math.min(i+stride,pts.length);
        for(let j=i;j<end;j++){
           if(!Number.isFinite(pts[j][1]))gap=true;
           if(pts[j][1]<pts[lo][1])lo=j;
           if(pts[j][1]>pts[hi][1])hi=j;
        }
        if(gap){for(let j=i;j<end;j++)add(j)}
        else for(const j of new Set([i,Math.min(lo,hi),Math.max(lo,hi),end-1]))add(j);
      }
      if(!start)closed+='L'+x1+' '+B+'H'+x0+'Z';
      if(d&&v.fill!=='none'&&(v.fill!=='auto'||series.length===1)){
        const key=id+'f'+k;
        const stripes={stripes:'M0 7L7 0',horiz:'M0 3.5H7',vert:'M3.5 0V7',grid:'M0 3.5H7M3.5 0V7',diag:'M0 7L7 0M0 0L7 7'};
        const pattern=v.fill==='dots'?'<circle cx="2" cy="2" r="1.4" fill="'+v.fillColor+'"/>':stroke(stripes[v.fill]||'',v.fillColor,1.35);
        const hatch=v.fill==='dots'||Object.hasOwn(stripes,v.fill);
        if(hatch)defs+='<pattern id="'+key+'" patternUnits="userSpaceOnUse" width="7" height="7">'+pattern+'</pattern>';
        shape+='<path d="'+closed+'" fill="'+(hatch?'url(#'+key+')':v.fillColor)+'" opacity="'+(hatch?.4:.14)+'"/>';
      }
      if(extrusion){
        const layers=Math.ceil(extrusion);
        const step=Math.max(1,Math.ceil(layers*pts.length/40000));
        for(let z=layers;z>0;z-=step){
          if(d&&drawLine)shape+=stroke(d,v.color,v.width+1,'transform="translate('+z+' -'+z+')" opacity=".14"');
          else if(points&&z===layers)shape+='<g transform="translate('+z+' -'+z+')" opacity=".23">'+markers+'</g>';
        }
      }
      if(d&&drawLine){
        const dash={dash:'8 4',dot:'2 3',dashdot:'9 3 2 3'}[v.dash];
        shape+=stroke(d,v.color,v.width,'stroke-linejoin="round"'+(dash?' stroke-dasharray="'+dash+'"':''));
      }
      shape+=markers+values;
   }
   canvas.innerHTML='<svg data-fg7="true" xmlns="http://www.w3.org/2000/svg" width="'+W+'" height="'+H+'" viewBox="0 0 '+W+' '+H+'"><defs>'+defs+'</defs>'+base+
    '<g clip-path="url(#'+clip+')">'+shape+'</g>'+front+labels+'<path class="rs-cross" stroke="#607c8f" stroke-dasharray="4 3" fill="none"/></svg><div class="rs-pop" hidden></div>';
   const svg=canvas.firstChild;
   svg.fg7={L,R,T,B,X,Y,at,style:s,names,inks,profile};
   let gesture;
   function pos(e){
     const rect=canvas.getBoundingClientRect();
     const x=(e.clientX-rect.left)*W/rect.width,y=(e.clientY-rect.top)*H/rect.height;
     return [Math.min(R,Math.max(L,x)),Math.min(B,Math.max(T,y))];
   }
   canvas.title=t('按 Shift 从左向右框选放大，反向恢复。拖动平移，双击复位。','Shift-drag right to zoom, left to reset. Drag to pan. Double-click to reset.');
   const reset=()=>{for(const q of a){q.min='';q.max=''}redraw()};
   canvas.ondblclick=reset;
   canvas.onpointerdown=e=>{
     if(e.button!==0)return;
     const [x,y]=pos(e);if(x===L||x===R||y===T||y===B)return;
     if(e.isTrusted)canvas.setPointerCapture(e.pointerId);
     gesture={x,y,zoom:e.shiftKey};
   };
   canvas.onpointercancel=()=>{gesture=null;canvas.onpointerleave()};
   canvas.onpointerup=e=>{
     if(!gesture)return;
     const {x,y,zoom}=gesture;gesture=null;
     const [u,v]=pos(e);const dx=u-x,dy=v-y;
     if(Math.abs(dx)<5&&Math.abs(dy)<5)return;
     const stop=x=>{x.stopPropagation();x.preventDefault()};
     canvas.addEventListener('click',stop,{once:true,capture:true});
     setTimeout(()=>canvas.removeEventListener('click',stop,true),0);
     if(zoom&&dx<0)return reset();
     for(let j=0;j<(y2?3:2);j++){
       const [lo,hi]=range[j],axis=a[j],time=pane==='line'&&!j;
       const distance=j?dy:dx;if(Math.abs(distance)<5)continue;
       const vAt=z=>j?lo+((B-z)/(B-T))*(hi-lo):at(z);
       const shift=(j?dy/(B-T):-dx/(R-L))*(hi-lo);
       let low=zoom?vAt(j?y:x):lo+shift,high=zoom?vAt(j?v:u):hi+shift;
       if(high<low)[low,high]=[high,low];
       if(time){
          const count=Math.round(high-low);
          low=Math.max(0,Math.min(bounds[0][1]-count,Math.round(low)));
          high=Math.min(bounds[0][1],count+low);
       }
       if(!Number.isFinite(high-low)||low>=high||Math.max(Math.abs(low),Math.abs(high))>1e36)continue;
       axis.min=low;axis.max=high;
     }
     redraw();
   };
   canvas.onpointerleave=()=>{canvas.querySelector('.rs-pop').hidden=true;canvas.querySelector('.rs-cross').setAttribute('d','')};
   canvas.onpointermove=e=>{
     if(gesture){
       const {x,y,zoom}=gesture,[u,v]=pos(e);
       canvas.querySelector('.rs-pop').hidden=true;
       canvas.querySelector('.rs-cross').setAttribute('d',zoom?'M'+x+' '+y+'H'+u+'V'+v+'H'+x+'Z':'M'+x+' '+y+'L'+u+' '+v);
       return;
     }
     if(!tooltip)return;
     const rect=canvas.getBoundingClientRect(),xp=(e.clientX-rect.left)*W/rect.width,yp=(e.clientY-rect.top)*H/rect.height;
     const r=tooltip(at(Math.min(R,Math.max(L,xp))),yp,X,Y),pop=canvas.querySelector('.rs-pop');
     if(!r||X(r.x)<L-.1||X(r.x)>R+.1)return canvas.onpointerleave();
     const x=X(r.x);
     canvas.querySelector('.rs-cross').setAttribute('d','M'+x+' '+T+'V'+B);
     if(plan){
       const j=Math.round(r.x),row=composition(series,s,j,plan.ids);
       r.html=h(date(j))+plan.ids.map((i,k)=>'<div><i class="rs-dot" style="background:'+inks[i]+'"></i> '+h(names[i])+' · '+h(flt(row.values[k])+' '+series[i].unit)+(plan.percent&&!row.error?' · '+h(flt(row.parts[k]))+'%':'')+'</div>').join('')+
          (row.error?'<div>'+h(row.error)+'</div>':'');
     }
     pop.innerHTML=r.html;pop.hidden=false;pop.style.left=Math.max(0,Math.min(rect.width-pop.offsetWidth,x+(x>W*.5?-pop.offsetWidth-10:10)))+'px';pop.style.top='12px';
   };
 }


 // The picker uses only the input that also produced the profile. Never use
 // the main map's current selection while presenting a pinned or stale desk.

 function objectMapInput({inp,kind,list}){
    const xy=new Map(),areas=new Map(),bends=new Map(),lines=[];
    const ref={COORDINATES:xy,POLYGONS:areas,VERTICES:bends};
    let group='';
    const uid=s=>s.toUpperCase();
    for(const row of inp.split(/\r?\n|\r/)){
      const raw=row.split(';',1)[0].trim();
      if(!raw)continue;
      if(raw[0]==='['){group=raw.slice(1,raw.indexOf(']')).toUpperCase().trim();continue}
      const [id,a,b]=raw.split(/\s+/);
      if(!id||!a||!b)continue;
      const key=uid(id);
      if(Object.hasOwn(ref,group)){
        const point=[Number(a),Number(b)];
        if(!point.every(v=>Number.isFinite(v)&&Math.abs(v)<=1e90))continue;
        if(group==='COORDINATES'){xy.set(key,point);continue}
        const dst=ref[group];if(!dst.has(key))dst.set(key,[]);
        dst.get(key).push(point);
      }else if(['CONDUITS','PUMPS','ORIFICES','WEIRS','OUTLETS'].includes(group))
         lines.push([key,uid(a),uid(b)]);
    }
    const shapes=[];
    for(const [key,points] of areas)if(points.length>=3)shapes.push(['sub',key,points]);
    for(const [key,a,b] of lines)if(xy.has(a)&&xy.has(b))
       shapes.push(['link',key,[xy.get(a),...bends.get(key)||[],xy.get(b)]]);
    for(const [key,pt] of xy)shapes.push(['node',key,[pt]]);
    const names=new Map(list.map(v=>[uid(v),v]));
    return shapes.map(([type,k,pts])=>({type,pts,name:type===kind?names.get(k):null}));
 }
 function pickObject({inp,kind,list,current,append=false,apply}){
    if(!list?.length||kind==='sys'||document.getElementById('f7selectRoute'))return;
    const title={node:t('节点','Node'),sub:t('子汇水区','Subcatchment'),link:t('管段','Link')}[kind];
    const shapes=objectMapInput({inp,kind,list});
    const d=document.createElement('dialog');d.className='f7fig';d.id='f7selectRoute';
    const available=new Set(shapes.filter(o=>o.name).map(o=>o.name));
    d.innerHTML='<header>'+t('地图选取','Select on map')+' · '+title+'</header>'+
      '<div class="fg-endpoints"><label>'+t('查找','Find')+'<input type="search" spellcheck="false"></label><label>'+t('对象编号','Object ID')+'<select></select></label></div>'+
      '<div class="fg-map"><svg viewBox="0 0 860 420"></svg><div><button data-z="2" title="'+t('放大','Zoom in')+'">+</button><button data-z=".5" title="'+t('缩小','Zoom out')+'">−</button><button data-z="0">'+t('全图','Fit')+'</button></div></div>'+
      '<div class="fg-route-guide"></div><footer><span role="status"></span><button data-cancel>'+t('取消','Cancel')+'</button><button data-accept class="fgok">'+
        (append?t('加入列','Add column'):t('使用对象','Use selection'))+'</button></footer>';
    const q=k=>d.querySelector(k),svg=q('svg'),sel=q('select');
    let x0=Infinity,y0=Infinity,x1=-Infinity,y1=-Infinity;
    for(const {name,pts} of shapes)if(name)for(const [x,y] of pts){
       x0=Math.min(x0,x);y0=Math.min(y0,y);x1=Math.max(x1,x);y1=Math.max(y1,y);
    }
    const unit=Math.min(748/(x1-x0||1),338/(y1-y0||1));
    let z=1,ox=430,oy=210;
    const project=([x,y])=>[+((x-x0-(x1-x0)/2)*unit*z+ox).toFixed(2),+((y1-y-(y1-y0)/2)*unit*z+oy).toFixed(2)];
    function draw(){
      const value=sel.value;
      q('[data-accept]').disabled=!value;
      q('[role=status]').textContent=!value?t('未找到此编号','No matches'):value+(available.has(value)?'':t(' · 无可用坐标',' · No usable coordinates'));
      if(!available.size){q('.fg-map').hidden=true;return}
      let bg='',main='',selected='',tags='';
      const occupied=[],labels=[];
      for(const {type,name,pts} of shapes){
        const loc=pts.map(project),[x,y]=loc[0],hot=value===name;
        const attrs=name?' class="fg-pick" data-node="'+h(name)+'" role="button" aria-label="'+h(name)+'"':' pointer-events="none"';
        const c=hot?'#cf612d':name?'#127a74':'#b9cbd4';
        let body='<g'+attrs+'>'+(name?'<title>'+h(name)+'</title>':'');
        if(type==='node'){
          if(name)body+='<circle cx="'+x+'" cy="'+y+'" r="13" fill="transparent"/>';
          body+='<circle cx="'+x+'" cy="'+y+'" r="'+(hot?8:name?5:3)+'" stroke="white" stroke-width="1.8" fill="'+c+'"/>';
        }else{
          const path='M'+loc.map(pair=>pair.join(' ')).join('L')+(type==='sub'?'Z':'');
          if(type==='link'&&name)body+='<path d="'+path+'" stroke="transparent" stroke-width="17" fill="none"/>';
          body+='<path d="'+path+'" stroke="'+c+'" stroke-width="'+(hot?4:name?2:1.1)+'" stroke-linejoin="round" fill="'+(type==='sub'?hot?'#ffe6d3':name?'#d6efeb':'#edf4f4':'none')+'"/>';
        }
        if(name){
          main+=body+'</g>';
          if(hot)selected=body.replace(attrs,' pointer-events="none"')+'</g>';
          let a=x,b=y;
          if(type==='link'){
            const j=Math.floor(loc.length/2);a=(loc[j-1][0]+loc[j][0])*.5;b=(loc[j-1][1]+loc[j][1])*.5;
          }else if(type==='sub'){
            a=loc.reduce((n,p)=>n+p[0],0)/loc.length;b=loc.reduce((n,p)=>n+p[1],0)/loc.length;
          }else a+=21;
          labels.push({name,x:a,y:b,hot,c});
        }else bg+=body+'</g>';
      }
      for(const {name,x,y,hot,c} of labels.sort((a,b)=>Number(b.hot)-Number(a.hot))){
        const len=Math.min(90,name.length*4+4);
        if(!hot&&(x<0||x>860||y<0||y>420||occupied.length>150||occupied.some(([a,b,w])=>Math.abs(x-a)<len+w&&Math.abs(y-b)<19)))continue;
        occupied.push([x,y,len]);tags+=svgText(x,y+4,name.length>21?name.slice(0,20)+'…':name,'middle',c,fonts[0],hot?15:13,'pointer-events="none" font-weight="600" stroke="#fff" stroke-width="4" paint-order="stroke"');
      }
      svg.innerHTML=bg+main+selected+tags;
    }
    function choices(search='',selected=current){
      const options=list.filter(id=>id.toLowerCase().includes(search.toLowerCase()));
      sel.innerHTML=options.map(id=>'<option value="'+h(id)+'">'+h(id)+'</option>').join('');
      if(options.includes(selected))sel.value=selected;
      draw();
    }
    const xy=e=>new DOMPoint(e.clientX,e.clientY).matrixTransform(svg.getScreenCTM().inverse());
    function zoom(f,x=430,y=210){
      if(!f){z=1;ox=430;oy=210}
      else {const nz=Math.max(.5,Math.min(128,z*f));ox=x+(ox-x)*nz/z;oy=y+(oy-y)*nz/z;z=nz}
      draw();
    }
    let drag=null;
    svg.onwheel=e=>{e.preventDefault();const pt=xy(e);zoom(e.deltaY>0?.8:1.25,pt.x,pt.y)};
    const pick=name=>{if(name){q('[type=search]').value='';choices('',name)}};
    svg.onpointerdown=e=>{
       if(e.button!==0)return;
       drag={p:xy(e),ox,oy,name:e.target.closest('[data-node]')?.dataset.node};
       if(e.isTrusted)svg.setPointerCapture(e.pointerId);
    };
    svg.onpointermove=e=>{
      if(!drag)return;const p=xy(e),dx=p.x-drag.p.x,dy=p.y-drag.p.y;
      if(!drag.moved&&Math.hypot(dx,dy)<4)return;
      drag.moved=true;ox=drag.ox+dx;oy=drag.oy+dy;draw();
    };
    svg.onpointerup=()=>{if(drag&&!drag.moved)pick(drag.name);drag=null};
    svg.onpointercancel=()=>{drag=null};
    for(const b of d.querySelectorAll('[data-z]'))b.onclick=()=>zoom(+b.dataset.z);
    q('[type=search]').oninput=e=>choices(e.target.value.trim(),sel.value);
    sel.onchange=draw;q('[data-cancel]').onclick=()=>d.close();
    q('[data-accept]').onclick=()=>{if(sel.value){d.close();apply(sel.value)}};
    q('.fg-route-guide').textContent=available.size?t('单击图上对象，滚轮缩放，拖动平移。图上可选 ','Click an object, scroll to zoom or drag to pan. Mapped ')+available.size+' / '+list.length+
       t('。重叠对象或缺失坐标请用编号列表。','. Use the list for overlaps or missing geometry.'):t('无可用平面坐标，改用编号查找。','No usable coordinates. Search by ID instead.');
    d.onkeydown=e=>e.stopPropagation();d.onclose=()=>d.remove();document.body.append(d);choices();d.showModal();
 }

 function pickRoute({inp,network,from,to,apply}){
   if(document.getElementById('f7selectRoute'))return;
   const xy=new Map(),bends=new Map(),areas=new Map();
   const up=v=>v.toUpperCase(),known=network.node;
   let key='';
   for(const row of inp.split(/\r\n|\r|\n/)){
     const line=row.split(';',1)[0].trim();
     if(!line)continue;
     if(line[0]==='['){key=line.slice(1,line.indexOf(']')).toUpperCase().trim();continue;}
     if(!['COORDINATES','VERTICES','POLYGONS'].includes(key))continue;
     const [id,x,y]=line.split(/\s+/),pair=[Number(x),Number(y)];
     if(!id||!pair.every(v=>Number.isFinite(v)&&Math.abs(v)<1e90))continue;
     const uid=up(id);
     if(key==='COORDINATES'){if(known.has(uid))xy.set(uid,pair);continue}
     const ref=key==='VERTICES'?bends:areas;
     if(!ref.has(uid))ref.set(uid,[]);
     ref.get(uid).push(pair);
   }
   const eligible=new Set(network.starts),links=[];
   for(const {edges} of known.values())for(const e of edges){eligible.add(e.to.id);links.push(e)}
   const ids=[...eligible],names=ids.map(u=>xy.get(up(u))),coords=names.filter(Boolean);
   const coord=id=>xy.get(up(id)),valid=coords.length>=2;
   const controls=(name,all)=>'<label>'+name+'<select>'+all.map(v=>'<option value="'+h(v)+'">'+h(v)+'</option>').join('')+'</select></label>';
   const d=document.createElement('dialog');d.className='f7fig';d.id='f7selectRoute';
   d.innerHTML='<header>'+t('在地图选取剖面路径','Select a profile on the map')+'</header>'+
    '<div class="fg-endpoints">'+controls(t('起点','Start'),network.starts)+controls(t('终点','End'),ids)+
    '<button data-redo>'+t('重选两点','Pick again')+'</button></div>'+
    '<div class="fg-map"><svg viewBox="0 0 860 420" aria-label="'+t('管网地图','Network map')+'"></svg>'+
    '<div><button data-zoom="2" title="'+t('放大','Zoom in')+'">+</button><button data-zoom=".5" title="'+t('缩小','Zoom out')+'">−</button><button data-zoom="0">'+t('全图','Fit')+'</button></div></div>'+
    '<div class="fg-route-guide"></div><div class="fg-route-list"></div>'+
    '<footer><span role="status"></span><button data-cancel>'+t('取消','Cancel')+'</button>'+
    '<button data-accept class="fgok">'+t('使用路径','Use route')+'</button></footer>';
   const q=k=>d.querySelector(k),svg=q('svg'),[first,last]=d.querySelectorAll('select');
   first.value=from;last.value=to;
   const toPath=points=>'M'+points.map(pt=>pt.join(' ')).join('L');
   const point=id=>coord(id)&&project(coord(id));
   const round=x=>+x.toFixed(2);
   let minx=Infinity,miny=Infinity,maxx=-Infinity,maxy=-Infinity;
   for(const [x,y] of coords){minx=Math.min(x,minx);miny=Math.min(y,miny);maxx=Math.max(x,maxx);maxy=Math.max(y,maxy)}
   const k0=Math.min(716/(maxx-minx||1),330/(maxy-miny||1));
   const project=([x,y])=>[round((x-minx-(maxx-minx)/2)*k0*z+cx),round((maxy-y-(maxy-miny)/2)*k0*z+cy)];
   const path=e=>toPath([coord(e.from.id),...bends.get(up(e.id))||[],coord(e.to.id)].map(project));
   const clip=e=>coord(e.from.id)&&coord(e.to.id);
   let z=1,cx=430,cy=210,endPick=false,drag=null,pan=false,selected=[],message='';
   function diagram(){
     if(!valid){q('.fg-map').hidden=true;return}
     let backdrop='',pipes='',chosen='',stations='',tags='';
     const sel=new Set(selected);
     for(const ring of areas.values())if(ring.length>2)backdrop+='<path d="'+toPath(ring.map(project))+'Z"/>';
     for(const e of links)if(clip(e)){
       const use=sel.has(e),s='<path d="'+path(e)+'"><title>'+h(e.id+' · '+e.from.id+' → '+e.to.id)+'</title></path>';
       if(use)chosen+=s;else pipes+=s;
     }
     const occupied=[];
     const visit=ids.map((name,i)=>[i,name]).filter(([i])=>names[i]).sort((a,b)=>Number([first.value,last.value].includes(b[1]))-Number([first.value,last.value].includes(a[1])));
     const drawn=[];
     for(const [i,name] of visit){
       const [x,y]=point(name);
       if(x<-10||x>870||y<-10||y>430)continue;
       const start=first.value===name,finish=last.value===name,hot=start||finish;
       const c=start?'#06796b':finish?'#c45320':'#41677e';
       const caption=(hot?(start?'A · ':'B · '):'')+name;
       const label=caption.length>21?caption.slice(0,20)+'…':caption;
       const len=label.length*8+(hot?8:2),right=x+len+16<855;
       const w=right?x+12:x-12-len;
       if(hot||occupied.length<155&&!occupied.some(([a,b,u])=>Math.abs(y-u)<19&&a<w+len&&w<b)){
         occupied.push([w,w+len,y]);
         tags+=svgText(right?x+12:x-12,y+4,label,right?'start':'end',c,fonts[0],hot?15:13,'pointer-events="none" font-weight="600" stroke="white" stroke-width="4" paint-order="stroke"');
       }
       drawn.push('<g class="fg-pick" data-node="'+h(name)+'" tabindex="0" role="button" aria-label="'+h(name)+'"><title>'+h(name)+'</title>'+
         '<circle cx="'+x+'" cy="'+y+'" r="12" fill="transparent"/><circle cx="'+x+'" cy="'+y+'" r="'+(hot?8:5)+'" fill="'+c+'" stroke="#fff" stroke-width="2"/></g>');
     }
     stations=drawn.reverse().join('');
     svg.innerHTML='<g stroke="#d7e5e5" stroke-width="1" fill="#eff5f3">'+backdrop+'</g><g stroke="#8da6b6" stroke-width="2" fill="none">'+pipes+
       '</g><g data-route7="'+selected.length+'" stroke="#059883" fill="none" stroke-width="4.5" stroke-linejoin="round">'+chosen+'</g>'+tags+stations;
   }
   function update(){
     const a=first.value,b=last.value;
     selected=a&&b&&a!==b?network.paths(a).path(b):[];
     q('[data-accept]').disabled=!selected.length;
     q('.fg-route-list').textContent=selected.length?selected.map(e=>e.id).join(' → '):
       (a&&b?t('两点间没有顺向连通路径，请重选终点。','No downstream route. Pick another end.'):t('选择两点后显示管号顺序。','Choose both nodes to see the conduit list.'));
     q('.fg-route-guide').textContent=(!valid?t('可用坐标不足，改用上方列表。','Insufficient coordinates. Use the lists above.'):
       t('依次点击起、终点。滚轮缩放，拖动平移。','Click start, then end. Scroll to zoom, drag to pan.')+
       (coords.length<ids.length?t(' 缺坐标节点仅可在列表选择。',' Unlocated nodes are in the lists only.'):''))+
       t(' 按模型方向取管段最少的路径，不表示实际水流方向。',' Fewest conduits in input direction, not actual flow.');
     q('[role=status]').textContent=message||(!a||endPick?t('下一点 · ','Next · ')+(a?t('终点','End'):t('起点','Start')):
       selected.length?selected.length+t(' 条管道',' conduits'):t('另选终点','Choose another end'));
     diagram();
   }
   function pick(name){
     if(!name||!eligible.has(name))return;
     message='';
     if(endPick&&first.value){
       last.value=name;endPick=first.value===name||!network.paths(first.value).path(name).length;
     }else if(network.starts.includes(name)){
       first.value=name;last.value='';endPick=true;
     }else message=t('起点需要有下游管段。','Pick a start with a downstream conduit.');
     update();
   }
   const loc=e=>new DOMPoint(e.clientX,e.clientY).matrixTransform(svg.getScreenCTM().inverse());
   function zoom(r,x=430,y=210){
     if(!r){z=1;cx=430;cy=210}
     else {
       const nz=Math.max(.5,Math.min(128,z*r));
       cx=x+(cx-x)*nz/z;cy=y+(cy-y)*nz/z;z=nz;
     }
     diagram();
   }
   for(const b of d.querySelectorAll('[data-zoom]'))b.onclick=()=>zoom(+b.dataset.zoom);
   svg.onwheel=e=>{e.preventDefault();const a=loc(e);zoom(e.deltaY>0?.8:1.25,a.x,a.y)};
   svg.onpointerdown=e=>{
     if(e.button!==0)return;
     const p=loc(e);drag={x:p.x,y:p.y,cx,cy,name:e.target.closest('[data-node]')?.dataset.node};pan=false;
     if(e.isTrusted)svg.setPointerCapture(e.pointerId);
   };
   svg.onpointermove=e=>{
     if(!drag)return;
     const p=loc(e),dx=p.x-drag.x,dy=p.y-drag.y;
     if(!pan&&Math.hypot(dx,dy)<4)return;
     pan=true;cx=drag.cx+dx;cy=drag.cy+dy;diagram();
   };
   svg.onpointerup=e=>{if(drag&&!pan)pick(drag.name);drag=null};
   svg.onpointercancel=()=>{drag=null};
   svg.onclick=e=>{if(!e.isTrusted)pick(e.target.closest('[data-node]')?.dataset.node)};
   svg.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();pick(e.target.closest('[data-node]')?.dataset.node)}};
   first.onchange=()=>{last.value='';message='';endPick=true;update()};
   last.onchange=()=>{message='';endPick=false;update()};
   q('[data-redo]').onclick=()=>{last.value=first.value='';message='';endPick=false;update()};
   q('[data-cancel]').onclick=()=>d.close();
   q('[data-accept]').onclick=()=>{
     if(!selected.length)return;
     d.close();apply(first.value,last.value);
   };
   d.onkeydown=e=>e.stopPropagation();d.onclose=()=>d.remove();
   document.body.append(d);update();d.showModal();
 }


 function cloneChart(svg,title=''){
   if(!svg)return null;
   const c=svg.cloneNode(true),fg=svg.fg7;
   c.querySelector('.rs-cross')?.remove();
   c.setAttribute('xmlns','http://www.w3.org/2000/svg');
   if(!fg)return c;
   const s=fg.style,w=+c.getAttribute('width'),height=+c.getAttribute('height'),dy=s.legendSize+8;
   const keys=fg.names.map((name,i)=>[name,i]).filter(([,i])=>s.legend&&(fg.profile||!s.lines[i].hide));
   const ctx=document.createElement('canvas').getContext('2d');
   ctx.font=(s.legendItalic?'italic ':'')+(s.legendBold?'bold ':'')+s.legendSize+'px "'+s.legendFont+'"';
   const longest=Math.max(1,...keys.map(([name])=>ctx.measureText(name).width));
   const vertical=['left','right'].includes(s.position);
   const side=vertical&&keys.length?Math.min(300,Math.ceil(longest*(1+s.symbol/100)+38)):0;
   const band=keys.length?8+dy*keys.length:0;
   const top=s.position==='top'?band:0,extra=title?30:0,pad=side&&s.position==='left'?side:0;
   const wide=w+side,tall=extra+top+(s.position==='bottom'?band:0)+Math.max(height,side?band:0);
   const bg='<rect x="'+(-pad)+'" y="'+(-top-extra)+'" width="'+wide+'" height="'+tall+'" fill="'+s.panel+'"/>';
   const fit=(text,width,n)=>n>width?' textLength="'+Math.max(10,width)+'" lengthAdjust="spacingAndGlyphs"':'';
   let out=bg;
   if(title){
     ctx.font='13px Segoe UI';
     out+=svgText(10-pad,20-top-extra,title,'start','#173a4e',fonts[0],13,fit(title,wide-24,ctx.measureText(title).width));
     ctx.font=(s.legendItalic?'italic ':'')+(s.legendBold?'bold ':'')+s.legendSize+'px "'+s.legendFont+'"';
   }
   if(keys.length){
     const x=s.position==='right'?w:-pad,y=s.position==='bottom'?height:-top;
     const groupWidth=side||w,symbol=Math.max(1,Math.min((groupWidth-32)*.4,longest*s.symbol/100));
     out+='<g data-fg-legend="'+s.position+'" transform="translate('+x+' '+y+')">';
     const rect=' width="'+(groupWidth-8)+'" height="'+(band-6)+'" rx="3"';
     if(s.legendShadow)out+='<rect x="6" y="5"'+rect+' fill="#334657" opacity=".15"/>';
     out+='<rect x="3" y="2"'+rect+' fill="'+(s.transparent?'none':s.legendColor)+'" stroke="'+(s.legendFrame?'#bdcfd3':'none')+'"/>';
     keys.forEach(([name,i],j)=>{
       const sy=(j+.5)*dy+3;
       out+='<rect x="11" y="'+(sy-2)+'" width="'+symbol+'" height="5" rx="2" fill="'+fg.inks[i]+'"/>';
       out+=svgText(18+symbol,sy+s.legendSize*.36,name,'start',s.legendInk,s.legendFont,s.legendSize,
          fit(name,groupWidth-29-symbol,ctx.measureText(name).width)+emphasis(s.legendBold,s.legendItalic));
     });
     out+='</g>';
   }
   c.setAttribute('viewBox',(-pad)+' '+(-top-extra)+' '+wide+' '+tall);
   c.setAttribute('height',tall);c.setAttribute('width',wide);
   c.insertAdjacentHTML('afterbegin',out);
   return c;
 }
 function image(svg){
   return new Promise((resolve,reject)=>{
     const w=+svg.getAttribute('width'),h=+svg.getAttribute('height');
     const k=Math.min(3,9000/Math.max(w,h),Math.sqrt(15500000/w/h));
     const i=new Image();
     i.onload=()=>{
       try{
         const c=document.createElement('canvas');
         c.width=Math.floor(k*w);c.height=Math.floor(k*h);
         const ctx=c.getContext('2d');ctx.fillStyle='#fff';ctx.fillRect(0,0,c.width,c.height);
         ctx.drawImage(i,0,0,c.width,c.height);
         resolve({png:c.toDataURL('image/png'),width:c.width,height:c.height});
       }catch(e){reject(e)}
     };
     i.onerror=()=>reject(new Error(t('无法转成位图。','Could not rasterize this chart.')));
     i.src='data:image/svg+xml;charset=utf-8,'+encodeURIComponent(svg.outerHTML);
   });
 }
 const plain=x=>{
   if(typeof x==='number')return Number.isFinite(x)?String(x):'';
   const s=String(x??'').replace(/[\x00-\x1f]/g,' ');
   return /^\s*[=+@-]/.test(s)&&!Number.isFinite(+s)?"'"+s:s;
 };
 function tabulate(rows,pad=false,precision=''){
   if(typeof rows==='string')return rows;
   if(!rows?.length)return '';
   const widths=[];
   const size=s=>Array.from(s).reduce((n,c)=>n+(c.codePointAt(0)>255?2:1),0);
   const output=rows.map(r=>r.map((v,k)=>{
     const s=typeof v==='number'&&precision!==''?v.toFixed(+precision):plain(v);
     if(pad)widths[k]=Math.max(widths[k]||0,size(s));return s;
   }));
   return output.map(r=>pad?r.map((s,k)=>s+' '.repeat(widths[k]-size(s))).join('   ').trimEnd():r.join('\t')).join('\r\n');
 }
 function copyTarget(root){
   const action=root?.querySelector('.fgprint7');
   const read=action?.fg7;
   if(!read)return null;
   const svg=cloneChart(root.querySelector('.rs-chart svg,#fa7plot svg,.fp7held svg'),read.title);
   let text='';
   try{text=tabulate(read.rows())}catch(e){if(!svg){if(typeof toast==='function')toast(e.message,true);return null}}
   return {svg,text};
 }
 async function copyText(text){
   if(window.pywebview?.api&&typeof api==='function')return api('pro7',{op:'copyText',value:text})
   if(navigator.clipboard?.writeText){try{return await navigator.clipboard.writeText(text)}catch{}}
   const a=document.createElement('textarea');a.value=text;
   (document.querySelector('#f7preview')||document.body).append(a);
   a.select();const ok=document.execCommand('copy');a.remove();
   if(!ok)throw Error(t('无法写入剪贴板，请改用导出。','Clipboard unavailable. Try export instead.'));
 }
 function preview({title,rows,root,call,svgElement=null}){
   if(document.getElementById('f7preview'))return;
   const svg=cloneChart(svgElement||root?.querySelector('.rs-chart svg,#fa7plot svg,.fp7held svg,.fe7-chart svg'),'');
   if(svg){
     const rect=svg.viewBox?.baseVal;
     if(!(+svg.getAttribute('width')>0))svg.setAttribute('width',Math.round(rect?.width||950));
     if(!(+svg.getAttribute('height')>0))svg.setAttribute('height',Math.round(rect?.height||440));
   }
   const d=document.createElement('dialog');d.id='f7preview';d.className='f7fig';document.body.append(d);
   const q=key=>d.querySelector(key);
   const size=(key,val,cap)=>'<input data-'+key+' type="number" step="1" min="1" max="'+cap+'" value="'+val+'">';
   let cache=null;
   function content(){return cache??=rows()}
   d.innerHTML='<header>'+t('打印与复制','Print & copy')+' · '+h(title)+'</header><div class="fgbook"><aside>'+
     '<label>'+t('打印内容','Content')+'<select data-mode>'+(svg?'<option value="chart">'+t('图形','Chart')+'</option>':'')+
     '<option value="rpt">'+t('数据与表头','Text & data')+'</option></select></label>'+
     '<label>'+t('纸张','Paper')+'<select data-paper><option>A4</option><option>A3</option><option>Letter</option><option>Legal</option></select></label>'+
     '<label class="fgcheck"><input type="checkbox" data-land checked>'+t('横向','Landscape')+'</label>'+
     '<label>'+t('页眉','Header')+'<input data-head maxlength="128" value="'+h(title.slice(0,128))+'"></label>'+
     '<fieldset data-ranges hidden><legend>'+t('数据范围，表头保留','Range incl. headers')+'</legend><div></div></fieldset>'+
     '<fieldset data-pages><legend>'+t('输出页码','Print pages')+'</legend>'+size('first',1,1)+' – '+size('last',1,1)+'</fieldset>'+
     '<button data-text>'+t('复制数据','Copy data')+'</button>'+(svg?'<button data-image>'+t('复制图形','Copy graphic')+'</button>':'')+
     '<button data-save class="fgok">'+t('另存 PDF','Save PDF')+'</button><button data-printer>'+t('打印…','Print…')+'</button>'+
     '</aside><div id="f7paper"></div></div><section role="status"></section><footer><button data-prev>‹</button><span></span><button data-next>›</button>'+
     '<button data-close>'+t('关闭','Close')+'</button></footer>';
   let version=0,page=1,total=1,pic=null,settings=null,locked=false;
   const msg=(s='')=>q('section').textContent=s;
   const checked=(v,max)=>{if(!Number.isInteger(v)||v<1||v>max)throw Error(t('检查所选范围。','Check the selected range.'));return v};
   function sliced(){
      const a=content();
      if(!q('[data-r1]'))return a;
      const pick=(k,n)=>checked(+q('[data-'+k+']').value,n);
      const i=pick('r1',a.length-1),j=pick('r2',a.length-1),k=pick('c1',a[0].length),l=pick('c2',a[0].length);
      if(i>j||k>l)throw Error(t('起点不能在终点之后。','Start must not exceed end.'));
      return [a[0],...a.slice(i,j+1)].map(r=>r.slice(k-1,l));
   }
   async function view(reset=true){
     const version0=++version;
     settings=null;msg(t('正在排版…','Preparing pages…'));q('#f7paper').innerHTML='';
     try{
       if(reset)page=1;
       const kind=q('[data-mode]').value,chart=kind==='chart';
       const a={op:'preview',kind,page,header:q('[data-head]').value,paper:q('[data-paper]').value,landscape:q('[data-land]').checked,size:8,auto:true};
       const ranges=q('[data-ranges]');ranges.hidden=true;
       if(chart){
         pic??=await image(svg);
         a.width=pic.width;a.height=pic.height;
       }else{
         const rows=content();
         if(Array.isArray(rows)&&rows.length>1&&rows[0]?.length){
            ranges.hidden=false;
            if(!q('[data-r1]')){
              const n=rows.length-1,m=rows[0].length;
              ranges.querySelector('div').innerHTML=t('行','Rows')+'<br>'+size('r1',1,n)+' – '+size('r2',n,n)+'<br>'+t('列','Cols')+'<br>'+size('c1',1,m)+' – '+size('c2',m,m)+
                '<label>'+t('小数位','Decimals')+'<select data-dec><option value="">'+t('原值','Full')+'</option>'+[0,1,2,3,4,5,6].map(n=>'<option>'+n+'</option>').join('')+'</select></label>';
            }
         }
         a.text=tabulate(sliced(),true,q('[data-dec]')?.value);
       }
       if(version0!==version)return;
       const result=await call('print7',a);
       if(version0!==version||!d.open)return;
       page=result.page;total=result.total;
       if(reset)for(const k of ['first','last']){
         q('[data-'+k+']').max=total;q('[data-'+k+']').value=k==='first'?1:total;
       }
       const graphic=chart?'<image href="'+pic.png+'" x="'+result.image[0]+'" y="'+result.image[1]+'" width="'+result.image[2]+'" height="'+result.image[3]+'"/>':'';
       const lines=result.lines.map(([x,y,txt,pt,font,c,w])=>svgText(x,y,txt,'start',/^#[0-9a-f]{6}$/i.test(c)?c:'#12344a',font==='mono'?'Consolas':fonts[0],pt,w?'textLength="'+w+'" lengthAdjust="spacingAndGlyphs"':'')).join('');
       q('#f7paper').innerHTML='<svg viewBox="0 0 '+result.width+' '+result.height+'">'+graphic+lines+'</svg>';
       q('footer span').textContent=page+' / '+total;
       q('[data-prev]').disabled=page<=1;q('[data-next]').disabled=page>=total;
       msg(chart?result.dpi+' dpi':result.size+' pt'+(result.wrapped?t(' · 长行已换行',' · Long rows wrapped'):''));
       settings=a;
     }catch(e){if(version0===version)msg(e.message)}
   }
   d.onchange=e=>{if(!e.target.closest('[data-pages]'))view()};
   for(const dir of ['prev','next'])q('[data-'+dir+']').onclick=()=>{page+=dir==='next'?1:-1;view(false)};
   for(const mode of ['save','printer','text','image']){
     const button=q('[data-'+mode+']');if(!button)continue;
     button.onclick=async()=>{
        if(locked)return;locked=true;
        try{
           if(mode==='text'){
             const raw=q('[data-mode]').value==='chart';
             await copyText(tabulate(raw?content():sliced(),false,raw?'':q('[data-dec]')?.value));
             msg(t('已复制数据。','Data copied.'));
           }else if(mode==='image'){
             pic??=await image(svg);
             if(window.pywebview?.api&&typeof api==='function'){
               await api('pro7',{op:'image',format:'png',png:pic.png,clipboard:true})
             }else{
             if(!navigator.clipboard?.write||typeof ClipboardItem==='undefined')throw Error(t('未启用图形剪贴板，请用 SVG 或 PDF。','Image clipboard unavailable. Use SVG or PDF.'));
             const bytes=Uint8Array.from(atob(pic.png.split(',')[1]),c=>c.charCodeAt(0));
             await navigator.clipboard.write([new ClipboardItem({'image/png':new Blob([bytes],{type:'image/png'})})]);
             }
             msg(t('已复制图形。','Graphic copied.'));
           }else{
             if(!settings)throw Error(t('先检查预览。','Check the preview first.'));
             const first=checked(+q('[data-first]').value,total),last=checked(+q('[data-last]').value,total);
             if(last<first)throw Error(t('请按升序填写页码。','Use ascending page numbers.'));
             const result=await call('print7',{...settings,op:mode,first,last,png:settings.kind==='chart'?pic.png:null});
             msg(result?t('已提交 ','Submitted ')+(result.file||''):t('已取消。','Cancelled.'));
           }
        }catch(e){msg(e.message)}finally{locked=false}
     };
   }
   q('[data-close]').onclick=()=>d.close();d.onclose=()=>{version++;d.remove()};
   d.addEventListener('keydown',e=>e.stopPropagation());d.showModal();view();
 }
 function attach(slot,root,rows,title,call){
   const button=document.createElement('button');
   button.className='fgprint7';button.type='button';button.textContent=t('打印与复制','Print & copy');
   button.fg7={title,rows,root,call};button.onclick=()=>preview(button.fg7);
   slot.append(button);
 }
 // A selector owns a detached draft. Only its final OK calls commit; changing
 // a selector, map pick or the nested series editor cannot redraw the parent.
 function selection({owner,m,inp,mode,title,model,content,commit,active,canElapsed=false}){
   if(!owner?.isConnected||document.getElementById('fg72dlg'))return;
   const x=structuredClone(model),d=document.createElement('dialog');
   d.id='fg72dlg';d.className='f7fig fg72';d.dataset.mode=mode;d.setAttribute('aria-labelledby','fg72title');
   const field=(label,markup)=>'<label><span>'+h(label)+'</span>'+markup+'</label>';
   const option=(k,label,v)=>'<option value="'+h(k)+'"'+(String(k)===String(v)?' selected':'')+'>'+h(label)+'</option>';
   const select=(key,items,v)=>'<select data-d="'+key+'">'+items.map(([k,label])=>option(k,label,v)).join('')+'</select>';
   const button=(key,label,off=false)=>'<button type="button" data-do="'+key+'"'+(off?' disabled':'')+'>'+h(label)+'</button>';
   const label=(key,txt,items,v)=>field(txt,select(key,items,v));
   const base=Date.parse(m.start+'Z'),dt=m.step*1000;
   const stamp=i=>new Date(base+i*dt).toISOString().slice(0,19);
   const dateField=(k,txt,i)=>field(txt,'<input type="datetime-local" step="1" data-d="'+k+'" value="'+stamp(i)+'">');
   const foot=(okay,cancel)=>'<footer><button type="button" data-help>'+t('帮助','Help')+' · F1</button><div role="alert"></div><button type="button" data-cancel>'+cancel+'</button><button type="button" data-ok class="fgok">'+okay+'</button></footer>';
   d.innerHTML='<header id="fg72title">'+h(title)+'</header><div class="fg72lead">'+
     t('在这里集中修改。确定后更新全部设置，取消会保留原窗口。','Edit a draft. OK applies all selections together. Cancel leaves the original view unchanged.')+
     '</div><div class="fg72body"><div class="fg72fields"></div></div><div class="fg72dates">'+
     dateField('begin',t('开始','From'),x.begin)+dateField('end',t('结束','To'),x.end)+button('full',t('全时段','Full period'))+
     (canElapsed?'<label class="fg72tick"><input type="checkbox" data-d="elapsed"'+(x.elapsed?' checked':'')+'>'+t('历时 (h)','Elapsed (h)')+'</label>':'')+
     '</div><div class="fg72range"></div>'+foot(t('确定','OK'),t('取消','Cancel'));
   const q=k=>d.querySelector(k),root=q('.fg72fields'),el=k=>q('[data-d="'+k+'"]');
   const kinds={sub:t('汇水区','Subcatchment'),node:t('节点','Node'),link:t('管段','Link'),sys:t('系统','System')};
   const types=Object.keys(kinds).filter(k=>m.ids[k]?.length&&m.vars[k]?.length&&!(mode==='variable'&&k==='sys')).map(k=>[k,kinds[k]]);
   const vars=k=>m.vars[k].map((v,j)=>[j,v[lang==='en'?'en':'zh']+(v.unit?' ('+v.unit+')':'')]);
   const controls=(o,{hideId=false,hideVar=false}={})=>label('kind',t('类别','Category'),types,o.kind)+
     (hideId||o.kind==='sys'?'':field(t('对象编号','Object ID'),'<div class="fg72object">'+select('id',m.ids[o.kind].map(v=>[v,v]),o.id)+button('map',t('地图','Map'))+'</div>'))+
     (hideVar?'':label('var',t('变量','Variable'),vars(o.kind),o.var));
   function choose(o,host,changed){
     const get=k=>host.querySelector('[data-d="'+k+'"]');
     get('kind').onchange=e=>{
       o.kind=e.target.value;o.id=m.ids[o.kind][0];
       const next={sub:4,node:0,link:0,sys:4}[o.kind];o.var=m.vars[o.kind][next]?next:0;changed('kind');
     };
     if(get('var'))get('var').onchange=e=>{o.var=+e.target.value;changed('var')};
     if(get('id')){
       get('id').onchange=e=>{o.id=e.target.value;changed('id')};
       host.querySelector('[data-do=map]').onclick=()=>pickObject({inp,kind:o.kind,list:m.ids[o.kind],current:o.id,apply:id=>{
         if(host.isConnected&&d.open){o.id=id;changed('id')}
       }});
     }
   }
   function attach(w,accept){
     const get=key=>w.querySelector(key);
     const clear=()=>{get('[role=alert]').textContent=''};
     // A failed attempt belongs to the previous values, not the corrected draft.
     w.addEventListener('input',clear,true);
     w.addEventListener('change',clear,true);
     w.addEventListener('click',e=>{if(e.target.closest('[data-do]'))clear()},true);
     get('[data-help]').onclick=()=>window.HelpDesk7?.contextual(w);
     get('[data-cancel]').onclick=()=>w.close();
     get('[data-ok]').onclick=()=>{
       const out=get('[role=alert]');out.textContent='';
       try{
         if(!owner.isConnected||!active())throw Error(t('计算结果已变化。请取消并重新打开。','Results changed. Cancel and reopen.'));
         accept();w.close();
       }catch(e){out.textContent=e.message||String(e)}
     };
     w.onkeydown=e=>{if(e.key!=='F1')e.stopPropagation()};
     w.onclose=()=>w.remove();document.body.append(w);w.showModal();
   }
   function range(){
     const index=k=>(Date.parse(el(k).value+'Z')-base)/dt;
     const a=Math.max(0,Math.ceil(index('begin'))),b=Math.min(m.n-1,Math.floor(index('end')));
     const valid=Number.isInteger(a)&&Number.isInteger(b)&&a<=b;
     q('.fg72range').textContent=valid?(b-a+1)+t(' 个保存点  ·  ',' saved times  ·  ')+stamp(a).replace('T',' ')+' – '+stamp(b).replace('T',' '):
        t('此时段没有保存点。请检查起止时间。','No saved times in this range. Check both dates.');
     q('.fg72range').classList.toggle('bad',!valid);
     if(valid){x.begin=a;x.end=b}
     return valid;
   }
   el('begin').oninput=el('end').oninput=el('begin').onchange=el('end').onchange=range;
   q('[data-do=full]').onclick=()=>{el('begin').value=stamp(0);el('end').value=stamp(m.n-1);range()};
   range();
   const tools={x,d,root,el,q,types,vars,controls,choose,field,select,label,button,foot,attach};
   const validateDraft=content(tools);
   attach(d,()=>{
     if(!range())throw Error(q('.fg72range').textContent);
     if(canElapsed)x.elapsed=el('elapsed').checked;
     validateDraft?.();commit(x);
   });
   return d;
 }
 function seriesSelection(options){
   const {mode,m}=options,line=mode==='line';
   return selection({...options,content({x,d,root,controls,choose,field,label,button,foot,attach,vars}){
     const key=p=>JSON.stringify([p.kind,p.id,p.var]);
     const show=p=>(p.kind==='sys'?t('系统','System'):p.id)+' · '+vars(p.kind)[p.var][1];
     const sides=[['',t('自动','Auto')],['left',t('左轴','Left')],['right',t('右轴','Right')]];
     function edit(j){
       if(document.getElementById('fg72item'))return;
       const add=j===x.items.length;
       const w=document.createElement('dialog'),copy=structuredClone(x.items[add?0:j]);
       if(add){
         copy.slot=-1;copy.legend='';copy.axis='';
         const vacant=p=>!x.items.some(o=>key(o)===key(p));
         const id=m.ids[copy.kind].find(id=>vacant({...copy,id}));
         if(id)copy.id=id;
         else{const v=m.vars[copy.kind].findIndex((a,i)=>a.unit===m.vars[copy.kind][copy.var].unit&&vacant({...copy,var:i}));if(v>=0)copy.var=v}
       }
       w.id='fg72item';w.className='f7fig fg72';w.setAttribute('aria-labelledby','fg72edtitle');
       w.innerHTML='<header id="fg72edtitle">'+(add?t('添加序列','Add series'):t('编辑序列','Edit series'))+'</header><div class="fg72body"><div class="fg72grid"></div></div>'+
         foot(t('接受','Accept'),t('取消','Cancel'));
       const host=w.querySelector('.fg72grid');
       function draw(){
         host.innerHTML=controls(copy)+label('axis',t('纵轴','Y axis'),sides,copy.axis)+
           field(t('图例文字','Legend title'),'<input data-d="legend" maxlength="100" value="'+h(copy.legend)+'" placeholder="'+h(show(copy))+'">');
         choose(copy,host,()=>{copy.legend='';draw()});
         host.querySelector('[data-d=legend]').oninput=e=>copy.legend=e.target.value;
         host.querySelector('[data-d=axis]').onchange=e=>copy.axis=e.target.value;
       }
       draw();attach(w,()=>{
         if(!d.open)throw Error(t('草稿已关闭。','Draft closed.'));
         copy.legend=host.querySelector('[data-d=legend]').value.trim();
         if(!str(copy.legend))throw Error(t('请检查图例文字。','Check the legend title.'));
         copy.axis=host.querySelector('[data-d=axis]').value;
         x.items[j]=copy;d.querySelector('[role=alert]').textContent='';drawList();
       });
     }
     function drawList(){
       root.innerHTML='<div class="fg72row"><b>'+t('数据序列','Data series')+' · '+x.items.length+' / 6</b>'+button('add',t('＋ 添加','＋ Add'),x.items.length>=6)+'</div>'+
         x.items.map((o,i)=>'<div class="fg72line" data-slot="'+i+'"><b>'+(i+1)+'</b><div><strong>'+h(o.legend||show(o))+'</strong><small>'+h((o.legend?show(o)+' · ':'')+sides.find(([k])=>k===o.axis)[1])+'</small></div>'+
           button('edit',t('编辑','Edit'))+button('up','↑',!i)+button('down','↓',i===x.items.length-1)+button('remove',t('移除','Remove'),x.items.length===1)+'</div>').join('');
       root.querySelector('[data-do=add]').onclick=()=>edit(x.items.length);
       for(const row of root.querySelectorAll('[data-slot]')){
         const i=+row.dataset.slot;
         row.onclick=e=>{
           const k=e.target.dataset.do;
           if(k==='edit')return edit(i);
           if(k==='remove'&&x.items.length>1)x.items.splice(i,1);
           else if(k==='up'||k==='down'){
             const j=i+(k==='up'?-1:1);
             if(!x.items[j])return;
             [x.items[i],x.items[j]]=[x.items[j],x.items[i]];
           }else return;
           drawList();
         };
       }
     }
     if(line)drawList();
     else{
       root.innerHTML='<div class="fg72pair"><div></div><div></div></div>';
       x.items.forEach((o,i)=>{
         const part=root.firstElementChild.children[i];
         function redraw(){
           part.innerHTML='<b>'+['X','Y'][i]+t(' 轴',' axis')+'</b>'+controls(o);
           choose(o,part,redraw);
         }
         redraw();
       });
     }
     return ()=>{
       if(!line)return;
       const fixed=new Map(),units=new Set();
       for(const o of x.items){
         const u=m.vars[o.kind][o.var].unit;
         units.add(u);
         if(o.axis){
           if(fixed.has(o.axis)&&fixed.get(o.axis)!==u)throw Error(t('同侧纵轴的单位不一致。','Conflicting units on one axis.'));
           fixed.set(o.axis,u);
         }
       }
       if(units.size>2||units.size===2&&fixed.size===2&&new Set(fixed.values()).size===1)
         throw Error(t('两侧纵轴各限一种单位。请检查轴分配。','Allow one unit per axis. Check the axis assignment.'));
     };
   }});
 }
 function actual(m,styles){if(m)defaults.set(m,styles)}
 return Object.freeze({compositionRows,attach,preview,copyTarget,editor,pickObject,pickRoute,render,initial,cloneChart,validate,readStyles,restore:actual,exportStyles,scale,tabulate,selection,seriesSelection});
})();
