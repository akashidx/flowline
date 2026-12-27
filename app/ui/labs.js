/* Explanatory geometry, not an invocation of the SWMM solver. */
window.FLLabs=(()=>{
 const definitions=[
  ['volume',['雨量换成多少水','Depth to volume'],[['A','场地水平面积','Plan area','m²',100,5000,100,1000],['P','雨深','Rain depth','mm',5,150,5,30],['T','历时','Duration','min',10,180,5,60]],'folded'],
  ['peak',['同一桶水，两种峰值','Same volume, two peaks'],[['V','流出总量','Volume released','m³',5,150,5,30],['D','橙线排出用时','Orange duration','min',15,240,5,60]],'results'],
  ['storage',['花园能留多少空间','Ponding space'],[['G','平底有效面积','Flat pond area','m²',10,300,5,120],['H','允许表面水深','Pond depth','mm',10,300,5,150]],'placement']
 ]
 function card(i,en){
  const t=(z,e)=>en?e:z,k=definitions[i]
  return `<div class="lc-method"><b>${t('拖动滑块，观察数值如何变化','Drag a slider and watch the values change')}</b><span>${t('概念演示，不会改动工程','Teaching example · project unchanged')}</span></div>
  <div class="lc-lab"><div>${k[2].map(([id,z,e,u,min,max,step,v])=>`<label for="lab-${id}"><span>${t(z,e)}</span><output id="lab-val-${id}">${v} ${u}</output></label><input type="range" id="lab-${id}" min="${min}" max="${max}" value="${v}" step="${step}" data-unit="${u}">`).join('')}<button class="lc-under" data-learn="reset">${t('恢复示例值','Restore example values')}</button></div>
  <div class="lc-chart" aria-live="polite"></div></div><div class="lc-rule"></div>`
 }
 function compute(i,host,en){
  const t=(z,e)=>en?e:z,f=x=>+x.toFixed(3)
  const [a,b,d]=definitions[i][2].map(([id,z,e,u])=>{
   const v=+host.querySelector('#lab-'+id).value
   host.querySelector('#lab-val-'+id).textContent=v+' '+u
   return v
  })
  const view=host.querySelector('.lc-chart'),notes=host.querySelector('.lc-rule')
  const svg=content=>`<svg viewBox="0 0 460 224" fill="none" aria-hidden="true">${content}</svg>`
  const line=(x,y,X,Y,c='#a4b9bc')=>`<path d="M${x} ${y}L${X} ${Y}" stroke="${c}" stroke-width="1.3"/>`
  const label=(x,y,s,anchor='start',c='#395967')=>`<text x="${x}" y="${y}" text-anchor="${anchor}" fill="${c}" font-size="12">${s}</text>`
  const head=(v,u,name)=>`<div><strong>${v} ${u}</strong><span>${name}</span></div>`
  let left,right,caption,why,tryIt,art
  if(i===1){
   const p=a*2000/60/b,ref=a*2000/60/120,peak=Math.max(p,ref),end=Math.max(120,b)
   let axes=label(38,18,'L/s')+label(446,209,'min','end')
   for(let k=0;k<=4;k++){
    const x=49+k*95,y=180-37*k
    axes+=line(49,y,429,y,'#d9e4e6')+label(40,y+4,f(peak*k/4),'end')+label(x,198,end*k/4,'middle')
   }
   const curve=(duration,value,c,dash='')=>{
    const x=380*duration/end,y=180-148*value/peak
    return `<path d="M49 180 L${49+x/3} ${y} L${49+x} 180 Z" fill="${c}" opacity=".09"/><path d="M49 180 L${49+x/3} ${y} L${49+x} 180" stroke="${c}" stroke-width="2.6" stroke-dasharray="${dash}"/>`
   }
   art=svg(axes+curve(120,ref,'#007e77')+curve(b,p,'#c05626','6 3'))
   left=head(f(p),'L/s',t('橙色虚线','Orange dashed')+' · '+b+' min')
   right=head(f(ref),'L/s',t('青色实线','Teal solid')+' · 120 min')
   caption=t('两条曲线下的面积都代表 ','Both curves release ')+a+' m³'
   why=t('假设流量先升后降，曲线是三角形。总水量等于峰值乘以排水用时再除以 2。计算时立方米换成升，分钟换成秒。','For a triangular hydrograph, volume equals half the peak times the duration. Convert cubic metres to litres and minutes to seconds.')
   tryIt=t('把橙线调到 120 分钟，两条线重合。再试 60 分钟。时间减半时峰值翻倍。真实径流受降雨、下渗和管网影响，形状通常更复杂。','Set the orange curve to 120 min, then 60. Halving the time doubles the peak for this shape. Real hydrographs depend on rainfall, infiltration and routing.')
  }else{
   const water=a*b/1000,storage=i===2,h=storage?b*.255:b*.50,s=storage?.50+.43*Math.sqrt(a/300):.45+.48*Math.sqrt(a/5000)
   const box=(z,color)=>`<path d="M230 ${108-z} l${180*s} ${55*s} -${180*s} ${55*s} -${180*s} -${55*s}Z" fill="${color}" stroke="#447c83" stroke-width="1.2"/>`
   let scene=box(0,'#d7bc93')
   for(const a of [-1,1]){
    const x=230+180*s*a
    scene+=`<path d="M230 ${108+110*s} L${x} ${108+55*s} v-${h} L230 ${108+110*s-h} Z" fill="${a>0?'#5baab0':'#338b9b'}"/>`
   }
   scene+=box(h,'#a4dcd9')+label(230,112+55*s-h,a+' m²','middle','#134556')
   const y=108+55*s,edge=230+180*s+5
   scene+=line(edge,y,edge+12,y)+line(edge,y-h,edge+12,y-h)+line(edge+6,y,edge+6,y-h,'#154654')+label(edge+8,y-h-11,b+' mm','middle')
   art=svg(label(8,19,t('示意 · 竖向夸大','Illustration · depth exaggerated'))+scene)
   left=head(f(water),'m³',storage?t('表面可用空间','Surface space'):t('落到场地的雨','Rain on the site'))
   right=storage?head(f(water*1000),'L',t('换算成升','In litres')):head(f(b*60/d),'mm/h',t('平均雨强','Mean intensity'))
   caption=a+' m² × '+b+' mm ÷ 1000 = '+f(water)+' m³'
   why=storage?t('只看平底、直壁、放空的水池。1 mm 厚的水覆盖 1 m² 就是 1 L。实际雨水花园有边坡、种植和不平的地表。','This assumes an empty flat basin with vertical sides. A 1 mm layer on 1 m² holds 1 litre. Real gardens have slopes, vegetation and uneven ground.'):t('1 mm 雨落到 1 m² 上就是 1 L。不扣除截留、下渗或蒸发。这个体积是降雨输入。','One millimetre on one square metre is one litre. This is the rainfall input, before interception, infiltration or evaporation.')
   tryIt=storage?t('把水深减半，再把面积翻倍。几何空间能一样，进水和排空表现未必相同。真实调蓄还要检查溢流标高、介质、排水和前期含水量。示例水深不作为设计建议。','Halve the depth and double the area. The space can match while inflow and drawdown differ. Check overflow levels, media, drainage and initial moisture. Values are illustrative.'):t('保持总雨深不变，把 60 分钟改成 30 分钟。平均雨强变成两倍，雨水体积不变。仅用平均雨强还无法推算径流峰值。','Keep depth fixed and change 60 min to 30 min. Intensity doubles while volume stays the same. Mean intensity alone cannot predict runoff peaks.')
  }
  view.innerHTML=`<div class="lc-nums">${left}${right}</div>${art}<b>${caption}</b>`
  notes.innerHTML=`<p>${why}</p><p><strong>${t('试一试　','Try this · ')}</strong>${tryIt}</p>`
 }
 return {definitions,card,compute}
})()
