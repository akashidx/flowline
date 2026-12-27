/* 5.1.010 INPUT YES, Cross Section Summary, one barrel.
   [size code, m, m, m², ft, ft, ft²]. Both units read independently at RPT precision.
   Rebuild and verify with tests7/arch7_engine.py. Never serialize rounded dimensions. */
(()=>{
'use strict';
const TABLE=[[1,0.28,0.46,0.1,0.92,1.5,1.1],
[2,0.34,0.56,0.15,1.13,1.83,1.65],
[3,0.39,0.66,0.2,1.29,2.17,2.2],
[4,0.46,0.72,0.26,1.5,2.38,2.8],
[5,0.57,0.92,0.41,1.88,3.02,4.4],
[6,0.68,1.11,0.59,2.22,3.65,6.4],
[7,0.8,1.3,0.82,2.61,4.26,8.8],
[8,0.91,1.49,1.06,3.0,4.88,11.4],
[9,1.02,1.65,1.33,3.33,5.42,14.3],
[10,1.14,1.85,1.64,3.75,6.08,17.7],
[11,1.37,2.24,2.38,4.5,7.33,25.6],
[12,1.57,2.59,3.21,5.17,8.5,34.6],
[13,1.83,2.92,4.13,6.0,9.58,44.5],
[14,1.97,3.1,4.8,6.46,10.17,51.7],
[15,2.21,3.51,6.13,7.26,11.5,66.0],
[16,2.46,3.91,7.6,8.07,12.83,81.8],
[17,2.71,4.29,9.21,8.88,14.06,99.1],
[18,0.33,0.43,0.1,1.08,1.42,1.1],
[19,0.38,0.53,0.15,1.25,1.75,1.6],
[20,0.46,0.61,0.2,1.5,2.0,2.2],
[21,0.51,0.71,0.27,1.67,2.33,2.9],
[22,0.61,0.89,0.42,2.0,2.92,4.5],
[23,0.74,1.07,0.6,2.42,3.5,6.5],
[24,0.84,1.24,0.83,2.75,4.08,8.9],
[25,0.97,1.45,1.08,3.17,4.75,11.6],
[26,1.09,1.63,1.37,3.58,5.33,14.7],
[27,1.19,1.8,1.68,3.92,5.92,18.1],
[28,1.32,1.96,2.03,4.33,6.42,21.9],
[29,1.45,2.11,2.42,4.75,6.92,26.0],
[30,0.79,1.02,0.65,2.58,3.33,7.0],
[31,0.91,1.17,0.87,3.0,3.83,9.4],
[32,1.04,1.35,1.14,3.42,4.42,12.3],
[33,1.17,1.52,1.45,3.83,5.0,15.6],
[34,1.3,1.68,1.79,4.25,5.5,19.3],
[35,1.4,1.85,2.16,4.58,6.08,23.2],
[36,1.5,2.06,2.55,4.92,6.75,27.4],
[37,1.6,2.21,2.98,5.25,7.25,32.1],
[38,1.7,2.41,3.44,5.58,7.92,37.0],
[39,1.8,2.62,3.94,5.92,8.58,42.4],
[40,1.91,2.84,4.46,6.25,9.33,48.0],
[41,2.01,2.97,5.04,6.58,9.75,54.2],
[42,2.11,3.25,5.62,6.92,10.67,60.5],
[43,2.21,3.48,6.26,7.25,11.42,67.4],
[44,2.31,3.61,6.92,7.58,11.83,74.5],
[45,1.4,1.85,2.04,4.58,6.08,22.0],
[46,1.45,1.93,2.23,4.75,6.33,24.0],
[47,1.5,2.06,2.42,4.92,6.75,26.0],
[48,1.55,2.13,2.6,5.08,7.0,28.0],
[49,1.6,2.21,2.88,5.25,7.25,31.0],
[50,1.65,2.34,3.07,5.42,7.67,33.0],
[51,1.7,2.41,3.25,5.58,7.92,35.0],
[52,1.75,2.49,3.53,5.75,8.17,38.0],
[53,1.8,2.62,3.72,5.92,8.58,40.0],
[54,1.85,2.69,3.99,6.08,8.83,43.0],
[55,1.91,2.84,4.27,6.25,9.33,46.0],
[56,1.96,2.9,4.55,6.42,9.5,49.0],
[57,2.01,2.97,4.83,6.58,9.75,52.0],
[58,2.06,3.12,5.11,6.75,10.25,55.0],
[59,2.11,3.25,5.39,6.92,10.67,58.0],
[60,2.16,3.33,5.67,7.08,10.92,61.0],
[61,2.21,3.48,5.95,7.25,11.42,64.0],
[62,2.26,3.53,6.22,7.42,11.58,67.0],
[63,2.31,3.61,6.6,7.58,11.83,71.0],
[64,2.36,3.76,6.87,7.75,12.33,74.0],
[65,2.41,3.81,7.25,7.92,12.5,78.0],
[66,2.46,3.86,7.53,8.08,12.67,81.0],
[67,2.54,3.91,7.9,8.33,12.83,85.0],
[68,2.57,4.09,8.27,8.42,13.42,89.0],
[69,2.62,4.24,8.64,8.58,13.92,93.0],
[70,2.67,4.29,9.01,8.75,14.08,97.0],
[71,2.72,4.34,9.38,8.92,14.25,101.0],
[72,2.77,4.52,9.75,9.08,14.83,105.0],
[73,2.82,4.67,10.13,9.25,15.33,109.0],
[74,2.87,4.72,10.5,9.42,15.5,113.0],
[75,2.92,4.78,10.96,9.58,15.67,118.0],
[76,3.0,4.83,11.33,9.83,15.83,122.0],
[77,3.02,5.0,11.71,9.92,16.42,126.0],
[78,3.07,5.05,12.17,10.08,16.58,131.0],
[79,2.84,4.04,9.01,9.33,13.25,97.0],
[80,2.9,4.11,9.48,9.5,13.5,102.0],
[81,2.95,4.27,9.75,9.67,14.0,105.0],
[82,3.0,4.32,10.13,9.83,14.17,109.0],
[83,3.05,4.39,10.59,10.0,14.42,114.0],
[84,3.1,4.55,10.96,10.17,14.92,118.0],
[85,3.15,4.67,11.43,10.33,15.33,123.0],
[86,3.2,4.75,11.8,10.5,15.58,127.0],
[87,3.25,4.83,12.26,10.67,15.83,132.0],
[88,3.3,4.95,12.73,10.83,16.25,137.0],
[89,3.35,5.03,13.19,11.0,16.5,142.0],
[90,3.4,5.18,13.56,11.17,17.0,146.0],
[91,3.45,5.23,14.03,11.33,17.17,151.0],
[92,3.51,5.31,14.59,11.5,17.42,157.0],
[93,3.56,5.46,14.96,11.67,17.92,161.0],
[94,3.61,5.51,15.51,11.83,18.08,167.0],
[95,3.66,5.66,15.98,12.0,18.58,172.0],
[96,3.71,5.71,16.44,12.17,18.75,177.0],
[97,3.76,5.87,16.91,12.33,19.25,182.0],
[98,3.81,5.94,17.47,12.5,19.5,188.0],
[99,3.86,5.99,18.02,12.67,19.67,194.0],
[100,3.91,6.07,18.58,12.83,19.92,200.0],
[101,3.96,6.22,19.05,13.0,20.42,205.0],
[102,4.01,6.27,19.6,13.17,20.58,211.0]];
const t=(a,b)=>lang==='en'?b:a,E=v=>String(v??'').replace(/[&<>"']/g,s=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[s])),
 U=v=>String(v??'').toUpperCase(),get=k=>document.getElementById('ar7'+k),fail=(a,b)=>{throw Error(t(a,b))},
 match=(row,id)=>U(row[0])===U(id),isCode=n=>Number.isInteger(n)&&n>=1&&n<=TABLE.length,
 standard=r=>r&&U(r[1])==='ARCH'&&isCode(+r[2])&&r.slice(3,6).every(x=>+x===0)?+r[2]:null;
function sizes(m){
 const f=U(m.rows('OPTIONS').find(r=>U(r[0])==='FLOW_UNITS')?.[1]||'CFS');
 if(!['CFS','GPM','MGD','LPS','MLD','CMS'].includes(f))fail('工程流量单位未识别。','Unrecognized project flow units.');
 const si=['LPS','MLD','CMS'].includes(f),i=si?1:4;
 return {unit:si?'m':'ft',flow:f,rows:TABLE.map(r=>[r[0],...r.slice(i,i+3)])}
}
function section(m,id){
 if(!id)return null;
 if(m.rows('CONDUITS').filter(r=>match(r,id)).length!==1||['PUMPS','WEIRS','ORIFICES','OUTLETS'].some(k=>m.rows(k).some(r=>match(r,id))))
   fail('管段编号不存在或不唯一。','Select an existing, unique conduit.');
 const rows=m.rows('XSECTIONS').filter(r=>match(r,id));
 if(rows.length>1)fail('断面行重复，先在模型数据中核对。','Review duplicate XSECTIONS rows first.');
 const r=rows[0];
 if(r&&(r.length>8||r[6]&&(!Number.isInteger(+r[6])||+r[6]<1)||r[7]&&(!Number.isInteger(+r[7])||+r[7]<0)))
   fail('先核对原断面的孔数、涵洞编号及附加字段。','Check barrel count, culvert code and extra fields first.');
 return r||null
}
function write(text,id,code,confirmed){
 if(!id||!isCode(code))fail('请选择管段和标准编号。','Choose a conduit and a standard code.');
 const m=Inp.parse(text),old=section(m,id),rows=m.rows('XSECTIONS');
 if(old&&!confirmed)fail('请确认替换该管段的断面。','Confirm replacement of this cross section.');
 if(standard(old)===code)fail('该管段已使用这一编号。','The conduit already uses this code.');
 const values=['ARCH',String(code),'0','0','0',old?.[6]||'1',...(old?.slice(7)||[])];
 if(old)rows.find(r=>match(r,id)).splice(1,old.length-1,...values);
 else rows.push([id,...values]);
 m.setRows('XSECTIONS',rows);
 return m.text()
}
let current=null;
function close(){
 const d=current;if(!d)return;
 current=null;d.abort.abort();d.el.close();d.el.oncancel=null;
 d.el.replaceChildren();d.el.classList.remove('ar7');d.el.removeAttribute('aria-label');d.focus?.focus?.()
}
function status(s,bad=false){get('message').textContent=s;get('message').classList.toggle('ar7bad',bad)}
function list(){
 const d=current,k=+get('sort').value,values=['height','width','area'].map(s=>get(s).value);
 for(const [i,x]of values.entries()){
   const el=get(['height','width','area'][i]);if(el.validity.badInput||x!==''&&(!Number.isFinite(+x)||+x<0))fail('最小值应为空或非负数字。','Minimums must be nonnegative or blank.')
 }
 d.visible=d.rows.filter(r=>values.every((x,i)=>x===''||r[i+1]>=+x)).sort((a,b)=>a[k]-b[k]||a[0]-b[0]);
 get('count').textContent=d.visible.length+' / '+TABLE.length;
 get('body').innerHTML=d.visible.map(r=>'<tr data-code="'+r[0]+'"><td><button type="button" aria-label="ARCH '+r[0]+'">'+r[0]+'</button></td>'+r.slice(1).map(v=>'<td>'+v.toFixed(2)+'</td>').join('')+'</tr>').join('')||
   '<tr><td colspan="4">'+t('没有满足条件的尺寸。','No sizes match the filters.')+'</td></tr>'
}
function draw(jump){
 const d=current,id=get('link').value,code=+get('code').value;
 get('save').disabled=true;
 const row=d.rows[code-1];
 for(const tr of get('body').querySelectorAll('tr[data-code]')){
   const active=+tr.dataset.code===code;
   tr.classList.toggle('ar7on',active);tr.querySelector('button').setAttribute('aria-pressed',active);
   if(active&&jump){
     const frame=get('scroll'),a=tr.getBoundingClientRect(),b=frame.getBoundingClientRect();
     if(a.top<b.top+40||a.bottom>b.bottom)frame.scrollTop+=a.top-b.top-frame.clientHeight*.36
   }
 }
 get('applyRow').textContent='';get('accept').hidden=true;
 if(!isCode(code)||!row){get('size').textContent='–';get('plot').replaceChildren();get('stats').replaceChildren();fail('请填 1 至 102 的整数编号。','Choose an integer code from 1 to 102.')}
 const [,height,width,area]=row,u=d.unit,H=128,W=242,k=Math.min(W/width,H/height),w=width*k,h=height*k,x=158-w/2,y=155-h;
 get('size').textContent='ARCH  '+code;
 get('stats').innerHTML=[t('满深','Depth'),t('最大宽','Max width'),t('单孔面积','Area per barrel')].map((s,i)=>'<div>'+s+'<strong>'+row[i+1].toFixed(2)+' <small>'+u+(i===2?'²':'')+'</small></strong></div>').join('');
 get('plot').innerHTML='<svg viewBox="0 0 360 203" role="img" aria-label="'+t('拱形管高宽外框','Depth and width envelope')+'">'+
  '<defs><pattern id="ar7grid" width="16" height="16" patternUnits="userSpaceOnUse"><path d="M16 0H0V16" fill="none" stroke="#deeceb" stroke-width="1"/></pattern></defs>'+
  '<rect width="360" height="203" fill="url(#ar7grid)"/><g fill="none" stroke="#6c968d" stroke-dasharray="4 4"><rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'"/><path d="M158 9V166"/></g>'+
  '<g transform="translate('+x+' '+y+') scale('+(w/100)+' '+(h/100)+')"><path d="M50 0C22 0 0 38 0 73C0 91 11 100 50 100S100 91 100 73C100 38 78 0 50 0Z" fill="#cbe7e1" stroke="#0c756e" stroke-width="2" vector-effect="non-scaling-stroke"/></g>'+
  '<path d="M'+x+' 171h'+w+'m0 -5v10M'+x+' 166v10M295 '+y+'v'+h+'m-5 0h10M290 '+y+'h10" fill="none" stroke="#9b663f" stroke-width="1.4"/>'+
  '<g text-anchor="middle" fill="#744b29" font-size="13"><text x="158" y="193">'+width.toFixed(2)+' '+u+'</text><text x="324" y="'+(y+h/2+4)+'">'+height.toFixed(2)+' '+u+'</text></g></svg>';
 const before=section(d.model,id);
 get('before').textContent=before?before.join('  '):id?t('无断面记录','No section row'):t('只查尺寸','Reference only');
 if(!id)return status(t('选择管段后可写入工程。','Select a conduit to write this section.'));
 get('applyRow').textContent=[id,'ARCH',code,0,0,0,before?.[6]||1,...(before?.slice(7)||[])].join('  ');
 if(!d.visible.some(r=>r[0]===code))return status(t('所选编号不满足筛选条件。请重新选择或清除条件。','This code is filtered out. Select another or reset filters.'),true);
 if(standard(before)===code)return status(t('当前管段已经使用此标准编号。','This conduit already uses the selected code.'));
 get('accept').hidden=!before;
 if(before&&!get('confirm').checked)return status(t('核对原断面后，勾选确认替换。','Review the existing section and confirm replacement.'));
 status(before?.[7]&&+before[7]?t('保留原涵洞编号，请复查其与拱形管是否相符。','Culvert code retained. Check its compatibility with ARCH.'):t('仅写入该管段的断面，写入后请重新模拟。','Only the selected section changes. Run the model again.'));
 get('save').disabled=false
}
function open(preselect=''){
 if(current||running||!model||document.querySelector('dialog[open]'))return false;
 if(document.getElementById('applyProps')?.classList.contains('pending'))document.getElementById('applyProps').click();
 if(page==='map'&&typeof cart!=='undefined')cart.stop();
 const el=document.getElementById('dialog');
 try{
   const data=sizes(model),u=data.unit,links=model.rows('CONDUITS'),label=t('标准拱形管尺寸','Standard arch pipe sizes');
   const d=current={...data,el,model,source,meta,abort:new AbortController(),focus:document.activeElement};
   const column=[t('编号','Code'),t('满深','Full depth')+' · '+u,t('最大宽','Max width')+' · '+u,t('单孔满管面积','Full area')+' · '+u+'²'];
   el.classList.add('ar7');el.setAttribute('aria-label',label);
   el.innerHTML='<header><strong>'+label+'</strong><span>SWMM 5.1.010 · '+E(data.flow)+'</span><label>'+t('管段','Conduit')+' <select id="ar7link"><option value="">'+t('仅查阅','Browse only')+'</option>'+links.map(r=>'<option value="'+E(r[0])+'">'+E(r[0])+'</option>').join('')+'</select></label></header>'+
   '<div class="ar7layout"><section><div class="ar7fields">'+['height','width','area'].map((s,i)=>'<label>'+[t('最小满深','Min depth'),t('最小宽度','Min width'),t('最小面积','Min area')][i]+' · '+u+(i===2?'²':'')+'<input id="ar7'+s+'" type="number" min="0" step="any" placeholder="–"></label>').join('')+
    '<button id="ar7reset">'+t('清除','Clear')+'</button></div><div class="ar7sort"><span id="ar7count"></span><label>'+t('升序','Sort by')+
    ' <select id="ar7sort">'+column.map((s,i)=>'<option value="'+i+'">'+s+'</option>').join('')+'</select></label></div>'+
    '<div id="ar7scroll"><table><thead><tr>'+column.map(s=>'<th>'+s+'</th>').join('')+'</tr></thead><tbody id="ar7body"></tbody></table></div></section>'+
    '<aside><div class="ar7pick"><strong id="ar7size"></strong><label>'+t('指定编号','Size code')+' <input id="ar7code" type="number" min="1" max="102" step="1" value="1"></label></div>'+
    '<div id="ar7plot"></div><div id="ar7stats"></div>'+
    '<p>'+t('高宽外框按比例绘制，轮廓为示意。表中尺寸取自引擎报告，保留两位小数。计算直接使用标准编号。','The envelope is scaled. The outline is schematic. Values use two decimals from the solver report. Calculations use the code.')+'</p>'+
    '<b>'+t('当前断面','Current section')+'</b><code id="ar7before"></code><b>'+t('拟写入','New')+' · [XSECTIONS]</b><code id="ar7applyRow"></code>'+
    '<label id="ar7accept"><input type="checkbox" id="ar7confirm"> '+t('确认替换此管段的断面','Replace the section of this conduit')+'</label></aside></div>'+
    '<footer><span id="ar7message" role="status"></span><button id="ar7cancel">'+t('取消','Cancel')+'</button><button id="ar7save">'+t('写入断面','Apply section')+'</button></footer>';
   el.oncancel=e=>{e.preventDefault();close()};
   const guard=fn=>e=>{try{fn(e)}catch(ex){get('save').disabled=true;status(ex.message,true)}};
   const on=(id,fn,event='click')=>get(id).addEventListener(event,guard(fn),{signal:d.abort.signal});
   function select(code){
     get('confirm').checked=false;if(code!=null)get('code').value=code;list();draw(true)
   }
   on('body',e=>{const tr=e.target.closest('tr[data-code]');if(tr){get('code').value=tr.dataset.code;get('confirm').checked=false;draw(false)}});
   on('code',()=>select(null),'input');
   on('sort',()=>select(null),'change');
   const reset=()=>{for(const k of ['area','height','width'])get(k).value=''};
   for(const k of ['area','height','width'])on(k,()=>{get('confirm').checked=false;list();draw(false)},'input');
   on('reset',()=>{reset();select(null)});
   on('link',()=>{const id=get('link').value;get('confirm').checked=false;reset();select(standard(section(model,id)))},'change');
   on('confirm',()=>draw(false),'change');on('cancel',close);
   on('save',()=>{
     if(Different())fail('工程已改变，请重新打开。','Project changed. Reopen this panel.');
     const text=write(source,get('link').value,+get('code').value,get('confirm').checked);
     close();edit(text,true);toast(t('已更新拱形管，请重新模拟。','Arch section updated. Run the model again.'))
   });
   function Different(){return running||model!==d.model||source!==d.source||meta!==d.meta}
   const existing=model.rows('XSECTIONS').find(r=>preselect?match(r,preselect):standard(r)&&links.some(l=>match(l,r[0])));
   get('link').value=preselect||existing?.[0]||links[0]?.[0]||'';
   el.showModal();guard(()=>select(standard(existing)||1))();return true
 }catch(e){if(current)close();toast(e.message,true);return false}
}
window.Flow7Arch={open};
if(window.Flow7Arch)window.Flow7Arch.sizes=sizes;
})();
