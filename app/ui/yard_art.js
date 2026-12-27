'use strict';
window.YardArt=(()=>{
 const f=(v,n=2)=>+v.toFixed(n)
 const time=n=>[Math.floor(n/3600),Math.floor(n/60)%60,n%60].map(v=>('0'+v).slice(-2)).join(':')
 function plan(v,en){
   const {area:a,x,y,capture:c}=v,t=(z,e)=>en?e:z,X=37+11*x,Y=238-11*y-110,W=11*a/10
   const label=(x,y,txt,cl='#394e53',anchor='middle',size=11)=>`<text x="${x}" y="${y}" font-size="${size}" fill="${cl}" text-anchor="${anchor}">${txt}</text>`
   const east=X+W/2<206
   const plants=(cx,cy,r,i)=>`<g transform="translate(${cx} ${cy}) rotate(${i*43})"><ellipse cx="2" cy="3" rx="${r}" ry="${.91*r}" fill="#547759" opacity=".21"/><circle r="${r}" fill="${['#94b992','#b7c99f','#87aa83','#a2b583'][i%4]}" stroke="#7e9f82" stroke-width=".9"/>${[20,120,220,320].map(k=>`<path d="M0 0q${r*.4} -2 ${r*.68} 0m-${r*.34} 0l3 -4" transform="rotate(${k})" fill="none" stroke="#547d64" stroke-width=".75"/>`).join('')}</g>`
   const symbol=(px,py,flip=false)=>`<path transform="translate(${px} ${py}) scale(${flip?-1:1} 1)" d="M0 0H-26m5 -4 -5 4 5 4" fill="none" stroke="#367eaa" stroke-width="1.8" stroke-linejoin="round"/>`
   return `<svg class="yc-plan" viewBox="0 0 437 264" role="img" aria-label="${t('院子平面示意，西侧绿地保留，东侧为铺装和花园','Courtyard plan with existing planting on the west side')}">
    <defs>
      <pattern id="ycTiles" width="17" height="11" patternUnits="userSpaceOnUse"><rect width="17" height="11" fill="#eae6da"/><path d="M0 0H17M0 5.5H17M4 0V5.5M13 5.5V11" stroke="#d7d4c9" stroke-width=".65"/></pattern>
      <pattern id="ycReeds" width="9" height="13" patternUnits="userSpaceOnUse"><rect width="9" height="13" fill="#188977"/><path d="M2 6L5 9 7 5" fill="none" stroke="#7fcb9e" stroke-width=".9"/></pattern>
    </defs>
    <g stroke="#8daca4" stroke-width=".8"><path fill="none" d="M37 10H144 M205 10H312M37 6V14 M312 6V14 M26 18V100M26 156V238 M22 18H30 M22 238H30"/></g>
    ${label(174,13,'25 m')}<g transform="translate(29 128) rotate(-90)">${label(0,0,'20 m')}</g>
    <rect x="37" y="18" width="275" height="220" fill="url(#ycTiles)" stroke="#82948c"/>
    <rect x="37" y="18" width="55" height="220" fill="#d7e4c8" stroke="#94ad8d"/>
    ${[[61,42,19],[74,65,13],[54,80,12],[69,109,18],[56,131,10],[72,152,14],[55,176,12],[68,210,19]].map(([x,y,r],i)=>plants(x,y,r,i)).join('')}
    <g opacity=".82">${[[130,38],[215,99],[271,67],[179,159],[261,189],[142,210]].map(([x,y])=>`<path d="M${x} ${y}v12m-3 -4 3 4 3 -4" fill="none" stroke="#839ca2" stroke-width="1.3"/>`).join('')}</g>
    <g id="ycRect" data-yard="drag">
     <rect x="${X}" y="${Y}" width="${W}" height="110" fill="url(#ycReeds)" stroke="#005646" stroke-width="1.6"/>
     <path d="M${X+2} ${Y+3}h${W-4}v104h-${W-4}Z" fill="none" stroke="#dff4cc" stroke-opacity=".7" stroke-width=".8" stroke-dasharray="2 3"/>
     <rect x="${X-4}" y="${Y-1}" width="${W+8}" height="112" fill="transparent"/>
    </g>
    <g pointer-events="none">${c?[.22,.5,.78].map(k=>symbol(east?X+W+34:X-34,Y+k*110,!east)).join(''):''}
    <g transform="translate(${X+W/2} ${Y+55}) rotate(-90)">
      <rect x="-30" y="-9" width="60" height="18" rx="3" fill="#065b51"/>
      ${label(0,4,a+' m²','#fff')}
    </g></g>
    <g pointer-events="none"><circle cx="174.5" cy="238" r="4" fill="#26668d" stroke="#fff" stroke-width="1.2"/><circle cx="335" cy="194" r="4" fill="#26668d"/>${label(346,198,t('自由排口','Free outfall'),'#26668d','start')}</g>
    <path d="M337 48l6 -20 6 20-6 -5z" fill="#234d50"/>${label(343,21,'N')}
    ${label(423,40,'1% ↓','#486062','end')}
    ${[[68,'#0a826f',t('雨水花园','Rain garden'),a],[110,'#b3c89e',t('原有绿地','Planting'),100],[152,'#d4c9b4',t('硬地','Paving'),400-a]].map(([yy,col,txt,val])=>`<rect x="331" y="${yy}" width="9" height="9" rx="1" fill="${col}"/>${label(346,yy+9,txt,'#42605e','start')}${label(346,yy+25,val+' m²','#193e40','start',13)}`).join('')}
    ${label(330,219,t('坡向南侧','Falls south'),'#475f67','start')}
    <path stroke="#395456" stroke-width="2" d="M37 248v6m0 -3h55m0 3v-6"/>${label(99,255,'5 m','#46636a','start')}
    ${label(312,255,'X '+f(x,3)+'  /  Y '+f(y,3)+' m','#096657','end')}
   </svg>`
 }
 const span=(d,full)=>full?d.n:Math.min(d.n,Math.round((d.minutes+Math.min(35,Math.max(15,d.minutes/2)))*60/d.step_s))
 function chart(d,full,en){
   const length=span(d,full),t=d.step_s,end=length*t,X=k=>f(50+k*605/length,1),top=Math.ceil(Math.max(d.current.peak_lps,d.design.peak_lps)*1.06*2)/2
   const Y=v=>f(191-143*v/top,1),stamp=d.minutes*60/t
   function path(r){
      const data=r.series
      let points='M50 191',ds=Math.max(1,Math.ceil(length/530))
      for(let i=0;i<length;i+=ds){
        let m=i,M=i
        for(let j=i+1;j<Math.min(i+ds,length);j++){
           if(data[j]<data[m])m=j
           if(data[j]>data[M])M=j
        }
        for(const k of new Set([Math.min(m,M),Math.max(m,M),Math.min(i+ds,length)-1]))points+=' L'+X(k+1)+' '+Y(data[k])
      }
      return points
   }
   const a=path(d.current),b=path(d.design)
   let grid=''
   for(let i=0;i<=4;i++){
     const val=top*i/4,y=Y(val),x=X(length*i/4)
     grid+=`<path stroke="#d9e4e0" d="M50 ${y}H655"/><text x="41" y="${y+4}" text-anchor="end">${f(val,3)}</text>
      <text x="${x}" y="212" text-anchor="${i===4?'end':i===0?'start':'middle'}">${f(end*i/240)} min</text>`
   }
   return `<svg viewBox="0 0 677 223" id="ycGraph" role="img" aria-label="${en?'Current and design outfall flows':'现状和设计排口流量过程'}">
     <g font-size="12" fill="#57717a">
     <rect x="50" y="7" width="${X(stamp)-50}" height="19" rx="3" fill="#c6e4f1"/>
     <text x="50" y="39" fill="#376679">${en?'Rain':'等强雨'} · ${d.minutes} min · ${d.intensity_mm_h} mm/h</text><text x="42" y="19" text-anchor="end">L/s</text>
     ${grid}
     <path d="M${X(stamp)} 48V191" stroke="#6d9eb5" stroke-dasharray="4 3"/>
     <path d="${b}V191 H50Z" fill="#cceae1" opacity=".65"/>
     <path d="${a}" stroke="#556e87" fill="none" stroke-width="2.4" stroke-dasharray="6 4"/>
     <path d="${b}" stroke="#00826e" fill="none" stroke-width="2.7"/>
     <g id="ycCross"><path stroke="#c67729" stroke-width="1.5" d="M0 46V191"/><circle r="4" fill="#556e87" stroke="white"/><circle r="4" fill="#00826e" stroke="white"/></g>
     </g></svg>`
 }
 function cursor(d,full,k,el){
   const L=span(d,full),g=el.querySelector('#ycCross')
   if(!g)return
   const top=Math.ceil(Math.max(d.current.peak_lps,d.design.peak_lps)*1.06*2)/2
   const val=[d.current,d.design].map(s=>k?s.series[k-1]:0)
   g.setAttribute('transform','translate('+(50+605*k/L)+',0)')
   g.querySelectorAll('circle').forEach((e,i)=>e.setAttribute('cy',191-143*val[i]/top))
   el.querySelector('#ycTime').textContent=time(k*d.step_s)
   el.querySelectorAll('.yc-flow-now b').forEach((e,i)=>e.textContent=val[i].toFixed(3)+' L/s')
   el.querySelector('#ycCursor').value=k
 }
 return {plan,time,span,chart,cursor}
})()
