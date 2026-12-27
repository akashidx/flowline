'use strict';
window.ShiftMap=(host,proof,items,t,events)=>{
 const W=852,H=565,margin=38,escT=s=>esc(String(s)),fmt=v=>+v.toFixed(3)
 let zoom=1,cx=0,cy=0,base=1,part,drag,delta=[0,0],measure=null
 const color=['#166958','#ecbd86','#167f75','#27658d','#bd4c29']
 const xy=([x,y])=>[fmt(W/2+(x-cx)*zoom),fmt(H/2-(y-cy)*zoom)]
 const bounds=pts=>{
   let a=Infinity,b=Infinity,c=-a,d=-b
   for(const [x,y]of pts){a=Math.min(x,a);b=Math.min(y,b);c=Math.max(c,x);d=Math.max(d,y)}
   return [a,b,c,d]
 }
 const shape=pts=>pts.map(p=>xy(p).join(',')).join(' ')
 const polygon=(pts,attrs)=>`<polygon points="${shape(pts)}" ${attrs}/>`
 const zoneData=Object.entries(proof.map.rings).map(([key,points])=>({key,points,box:bounds(points),locked:proof.capacity.protected.includes(key)}))
 const exclusions=proof.map.exclusions.map(points=>({points,box:bounds(points)}))
 function frame(pts,fill){
    const [a,b,c,d]=bounds(pts)
    cx=(a+c)/2;cy=(b+d)/2
    zoom=fill*Math.min((W-2*margin)/Math.max(.01,c-a),(H-2*margin)/Math.max(.01,d-b))
 }
 function fit(which='local'){
    if(which==='site')frame(zoneData.flatMap(z=>[[z.box[0],z.box[1]],[z.box[2],z.box[3]]]),.97)
    else if(which==='zone')frame(proof.map.rings[part.zone],.92)
    else if(which==='both')frame(part.xy.concat(part.xy.map(([x,y])=>[x+delta[0],y+delta[1]]),measure?.points||[]),.81)
    else{frame(part.xy,.39);base=zoom}
    paint()
 }
 const nice=n=>{const b=10**Math.floor(Math.log10(n));return n/b>=5?5*b:n/b>=2?2*b:b}
 const style=(fill,stroke,width=1.8)=>`fill="${fill}" stroke="${stroke}" stroke-width="${width}" stroke-linejoin="round"`
 function paint(){
    const l=cx-W/2/zoom,b=cy-H/2/zoom,r=cx+W/2/zoom,u=cy+H/2/zoom
    const visible=([a,c,x,y])=>a<=r&&x>=l&&c<=u&&y>=b
    const scale=nice(133/zoom),s=scale*zoom
    const outline=zoneData.filter(z=>visible(z.box))
    const site=outline.map(({key,points,locked})=>{
       const active=key===part.zone
       return polygon(points,style(active?'#e6efe8':locked?'url(#mvBan)':'#dddeda',active?'#416b6b':'#a6b6b1',active?2.8:1.4))
    }).join('')
    const labels=outline.length<80?outline.map(({key,box})=>{
       const x=(box[0]+box[2])/2,y=box[3]
       const [a,c]=xy([x,y])
       return (box[2]-box[0])*zoom>65&&c>16&&c<H-16?`<text x="${a}" y="${c-6}" font-weight="600" fill="#44615b" text-anchor="middle" paint-order="stroke" stroke="white" stroke-width="3">${escT(key)}</text>`:''
    }).join(''):''
    const other=items.filter(x=>x!==part&&visible(bounds(x.xy))).map(p=>polygon(p.xy,style('#91baca','#2e6385'))).join('')
    const avoid=exclusions.filter(z=>visible(z.box)).map(z=>polygon(z.points,style('url(#mvBan)','#ba6347'))).join('')
    const [x0,y0]=xy([0,0])
    host.innerHTML=`<svg viewBox="0 0 ${W} ${H}" id="mvDrawing" role="img" aria-label="${t('原位与提议位置','Original and proposed positions')}" xmlns="http://www.w3.org/2000/svg">
      <defs>
       <pattern id="mvBan" width="11" height="11" patternUnits="userSpaceOnUse" patternTransform="rotate(40)"><rect width="11" height="11" fill="#f3ddc9"/><path d="M0 0V11" stroke="#dfa67b" stroke-width="2.4"/></pattern>
       <pattern id="mvRuler" width="${s}" height="${s}" patternUnits="userSpaceOnUse" x="${x0%s}" y="${y0%s}"><path d="M${s} 0H0V${s}" fill="none" stroke="#809c87" stroke-width="1" opacity=".37"/></pattern>
       <marker id="mvShiftArrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0 0L8 4L0 8L2 4Z" fill="#173e46"/></marker>
      </defs>
      <rect width="${W}" height="${H}" fill="#f3f0e6"/>
      ${site}<rect width="${W}" height="${H}" fill="url(#mvRuler)"/>${avoid}${labels}${other}
      ${polygon(part.xy,style('#f4c794','#a65631',2.4)+' stroke-dasharray="8 4"')}
      <g id="mvNew">${polygon(part.xy,style('#118870','#07594f',3)+' fill-opacity=".78"')}</g>
      <g id="mvTop" pointer-events="none"></g>
      <g pointer-events="none">
       <rect x="16" y="15" width="170" height="53" rx="5" fill="#fffdf9" opacity=".95"/>
       <text x="30" y="38" font-size="16" font-weight="600" fill="#295456">${+scale.toPrecision(6)} m</text>
       <path d="M30 52h${s/2}" stroke="#234e50" stroke-width="5"/><path d="M${30+s/2} 52h${s/2}" stroke="#8ebbb2" stroke-width="5"/>
       <rect x="${W-65}" y="15" width="48" height="69" rx="5" fill="#fffdf9"/>
       <text x="${W-41}" y="36" font-size="15" text-anchor="middle" fill="#20494a">+Y</text>
       <path d="M${W-41} 73V46m-7 9 7-10 7 10" stroke="#20494a" stroke-width="2" fill="none"/>
      </g>
    </svg>`
    update()
 }
 // Label the measured distance even when the controlling edge is outside this view.
 function dimension(px,py,qx,qy,c,shown){
    if(!shown||!Number.isFinite(measure.distance))return ''
    const vx=qx-px,vy=qy-py,L=Math.hypot(vx,vy)
    const out=qx<6||qx>W-6||qy<6||qy>H-6
    const text=(out?t('至界 ','To edge '):'')+measure.distance.toFixed(3)+' m'
    const w=Math.max(94,text.length*9.5+20),hh=31
    let lo=0,hi=1
    for(const [p,v,a,b]of [[px,vx,w/2+8,W-w/2-8],[py,vy,hh/2+8,H-hh/2-8]]){
       if(!v){if(p<a||p>b)return '';continue}
       const f=(a-p)/v,g=(b-p)/v
       lo=Math.max(lo,Math.min(f,g));hi=Math.min(hi,Math.max(f,g))
    }
    if(lo>hi)return ''
    const m=px+vx*(lo+hi)/2,n=py+vy*(lo+hi)/2
    const offset=(hi-lo)*L<w+18?30:0
    const y=n<65?n+offset:n-offset
    if((m-w/2<190&&y<85)||(m+w/2>W-69&&y<100))return ''
    return `<g id="mvDimension"><rect x="${m-w/2}" y="${y-hh/2}" rx="5" width="${w}" height="${hh}" fill="${c}"/><text y="${y+6}" x="${m}" text-anchor="middle" font-weight="600" font-size="16" fill="white">${text}</text></g>`
 }
 function update(){
    const [a,b]=delta,[x,y]=[a*zoom,-b*zoom]
    const move=host.querySelector('#mvNew')
    move.setAttribute('transform',`translate(${x} ${y})`)
    const bad=measure&&!measure.allowed&&measure.cause!=='unchanged'
    move.firstElementChild.setAttribute('fill',bad?'#c3432d':'#118870')
    move.firstElementChild.setAttribute('stroke',bad?'#942814':'#07594f')
    const [l,d,r,u]=bounds(part.xy),[m,n]=xy([(l+r)/2,(d+u)/2])
    let overlay=''
    if(Math.hypot(x,y)>15)overlay+=`<path d="M${m} ${n}l${x} ${y}" stroke="#fcf9e8" stroke-width="5"/><path d="M${m} ${n}l${x} ${y}" stroke="#173e46" stroke-width="2.4" marker-end="url(#mvShiftArrow)"/><circle cx="${m}" cy="${n}" r="5" fill="#b15b30" stroke="white" stroke-width="2"/>`
    const shown=(m+x>0&&m+x<W&&n+y>0&&n+y<H)
    if(!shown)overlay+=`<rect x="220" y="507" width="410" height="35" rx="5" fill="#743b29"/><text x="${W/2}" y="530" text-anchor="middle" fill="white" font-size="15">${t('提议位置在画面外，点「看两处」','Outside this view. Choose Fit both.')}</text>`
    if(measure?.points?.length===2){
       const [[px,py],[qx,qy]]=measure.points.map(xy)
       const c=bad?'#ac3e22':'#2c6392'
       overlay+=`<path d="M${px} ${py}L${qx} ${qy}" stroke="white" stroke-width="5"/><path d="M${px} ${py}L${qx} ${qy}" stroke="${c}" stroke-width="3" stroke-dasharray="6 4"/><circle cx="${px}" cy="${py}" r="5" fill="${c}" stroke="white" stroke-width="1.6"/><circle cx="${qx}" cy="${qy}" r="5" fill="${c}" stroke="white" stroke-width="1.6"/>`
       overlay+=dimension(px,py,qx,qy,c,shown)
    }
    host.querySelector('#mvTop').innerHTML=overlay
 }
 function pt(e){
    return new DOMPoint(e.clientX,e.clientY).matrixTransform(host.firstElementChild.getScreenCTM().inverse())
 }
 function adjust(f,x=W/2,y=H/2){
    const nz=Math.min(base*50,Math.max(.000001,zoom*f))
    cx+=(x-W/2)*(1/zoom-1/nz);cy-=(y-H/2)*(1/zoom-1/nz);zoom=nz;paint()
 }
 host.onpointerdown=e=>{
    if(events.busy()||e.button!==0)return
    host.focus({preventScroll:true});host.setPointerCapture(e.pointerId);e.preventDefault()
    drag={pt:pt(e),at:!!e.target.closest('#mvNew'),delta,cx,cy,id:e.pointerId}
 }
 host.onpointermove=e=>{
    if(!drag||drag.id!==e.pointerId||events.busy())return
    const a=pt(e),x=(a.x-drag.pt.x)/zoom,y=-(a.y-drag.pt.y)/zoom
    if(drag.at)events.change(drag.delta[0]+x,drag.delta[1]+y)
    else{cx=drag.cx-x;cy=drag.cy-y;paint()}
 }
 host.onpointerup=host.onpointercancel=host.onlostpointercapture=()=>{drag=null}
 host.onwheel=e=>{
    e.preventDefault();if(drag||events.busy())return
    const p=pt(e)
    adjust(e.deltaY>0?.8:1.25,p.x,p.y)
 }
 host.onkeydown=e=>{
    if(events.busy())return
    const v=({ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,1],ArrowDown:[0,-1]})[e.key]
    if(!v)return
    e.preventDefault()
    const s=e.shiftKey?1:.1
    events.change(delta[0]+v[0]*s,delta[1]+v[1]*s)
 }
 return {fit,adjust,select(item){part=item;delta=[0,0];measure=null;fit()},
         set(x,y,report=null){delta=[x,y];measure=report;update()}}
}
