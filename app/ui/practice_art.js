/* Original schematic sections. All geometry and gradients are inline and self-contained. */
(function () {
  'use strict';
  const names = {
    bio:['生物滞留池','Bioretention cell'], garden:['雨水花园','Rain garden'],
    roof:['绿色屋顶','Green roof'], paving:['透水铺装','Permeable paving'],
    trench:['渗透沟','Infiltration trench'], swale:['植草沟','Vegetated swale'],
    barrel:['雨水桶','Rain barrel'], disconnect:['屋面断接','Downspout disconnection'],
    landscape:['下凹绿地','Sunken green space'], deseal:['去硬化','Depaving'],
    pond:['湿塘','Wet pond'], detention:['干式调蓄池','Dry detention basin']
  };
  const aliases = {bc:'bio', rg:'garden', gr:'roof', pp:'paving', it:'trench', vs:'swale',
    rb:'barrel', rd:'disconnect', depave:'deseal', wetpond:'pond'};
  let serial = 0;
  window.FLPracticeArt = function FLPracticeArt(id,en=false) {
    let key=String(id||'').toLowerCase().trim();
    key=aliases[key]||key;
    if (!Object.hasOwn(names,key)) return '';
    const uid='fla'+(++serial).toString(36)+'_';
    const L=(zh,us)=>en?us:zh, title=names[key][+!!en];
    const ink='#244347', blue='#126f9f', teal='#087167', gold='#b94c19',
      water='#86cdd9', edge='#685b45', dark='#254c42', white='#fffefa';
    const fill=t=>t[0]==='@'?'url(#'+uid+t.slice(1)+')':t;
    const m=(n,fn)=>Array.from({length:n},(_,i)=>fn(i)).join('');
    let state=8545;
    function rng(){state=(state*16807)%2147483647;return state/2147483647;}
    const r=(a,b)=>+(a+(b-a)*rng()).toFixed(1);
    function pen(f,s,w,a) {
      return `fill="${fill(f)}"${s?` stroke="${fill(s)}" stroke-width="${w}"`:''} ${a}`;
    }
    const p=(d,f='none',s=null,w=1,a='')=>`<path d="${d}" ${pen(f,s,w,a)}/>`;
    const b=(x,y,w,h,f,s=null,z=1,rx=0,a='')=>`<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${rx}" ${pen(f,s,z,a)}/>`;
    const e=(x,y,rx,ry,f,s=null,z=1,a='')=>`<ellipse cx="${x}" cy="${y}" rx="${rx}" ry="${ry}" ${pen(f,s,z,a)}/>`;
    const g=(body,a='')=>`<g ${a}>${body}</g>`;
    const group=(x,y,scale,body,angle=0)=>g(body,`transform="translate(${x} ${y}) rotate(${angle}) scale(${scale})"`);
    const use=(id,x,y,scale=1,angle=0)=>`<use href="#${uid+id}" transform="translate(${x} ${y}) rotate(${angle}) scale(${scale})"/>`;
    const symbol=(id,body)=>g(body,`id="${uid+id}"`);
    const label=(x,y,text,c,anchor='middle',size=13,weight=500)=>
      `<text x="${x}" y="${y}" fill="${c}" text-anchor="${anchor}" font-size="${size}" font-weight="${weight}">${text}</text>`;
    const patterned=(id,w,h,c,lines)=>`<pattern id="${uid+id}" patternUnits="userSpaceOnUse" width="${w}" height="${h}">${b(0,0,w,h,c)+lines}</pattern>`;
    const grad=(id,colors)=>`<linearGradient id="${uid+id}" x2="0" y2="1">${colors.map((c,i)=>`<stop offset="${100*i/(colors.length-1)}%" stop-color="${c}"/>`).join('')}</linearGradient>`;
    const dash='stroke-dasharray="4 4"';
    const mineral=['#c1b5a0','#f1e5ce','#d2c7b2','#f7efdc','#c7c9b9','#d9dacb'];
    function stone(x,y,s,i=0){
      let d='M-5 1Q-5 -1 -3 -2L1 -3Q4 -3 5 0L4 2Q3 3 1 3L-3 3Q-5 3 -5 1Z';
      return group(x,y,s,p(d,mineral[i%6],'#8d8876',.7),r(-21,21));
    }
    function dots(n,w,h,base){
      return m(n,i=>{const x=r(1,w-2),y=r(1,h-2);return i%3?
        e(x,y,r(.4,1),.6,base):p(`M${x} ${y}l1.7 -.5`,'none',base,.9);});
    }
    function grasses(kind) {
      const seed=kind===1, bloom=kind===2;
      let f='';
      if (bloom || seed) f+=m(seed?8:6,i=>{
        const h=r(-44,-21),x=r(-16,16);
        return p(`M0 0Q${x*.8} -16 ${x} ${h}`,'none','#49623f',1.1)+
          (seed?e(x,h,1.7,r(4,6),i%2?'#b08349':'#96542d'):group(x,h,.96,
            m(5,j=>group(0,0,1,e(0,-1.8,1.35,1.9,i%2?'#fff8cf':'#ef9c4f'),72*j))+e(0,0,1.2,1.2,'#9b6229')));
      });
      f+=m(19,i=>{
        const x=r(-20,20),h=r(-24,-13)+Math.round(Math.abs(x)/4),k=r(-3,3);
        return p(`M${k} 1Q${k+x*.3} ${h*.9} ${x} ${h}Q${k+x*.5} ${h*.7} ${k+1.7} 1Z`,
          ['#316445','#638747','#9aa353','#45653f','#94ad68'][i%5]);
      });
      return f;
    }
    function tree() {
      let f='';
      // Crown layers and tiny ink marks use a repeatable seed.
      const pads=[[-12,-58,25,20],[14,-62,21,22],[3,-80,19,18],[-26,-68,13,14],[26,-77,12,13],[-14,-86,14,14],[1,-95,12,9]];
      f+=pads.map(([x,y,w,h],i)=>e(x,y,w,h,['#7ca983','#6e9f74','#8fb587','#7aa97a','#88b789','#91bc8e','#a9c48f'][i])).join('');
      f+=p('M-3 0Q0 -22 -1 -37L-5 -66L1 -41L5 -78L3 -32Q2 -15 4 0Z','#74593f');
      f+=p('M0 -21L-11 -42L-25 -56M-11 -42L-13 -63M0 -36L21 -58L26 -68M13 -49L12 -67M1 -42L-8 -74','none','#604f3b',1.4);
      f+=p('M-2 0Q0 -27 -2 -41','none','#d9b584',.8);
      f+=pads.map(([x,y,w,h],i)=>m(15,j=>{
        const a=r(-3.14,3.14),l=r(.44,1.04),cx=+(x+w*l*Math.cos(a)).toFixed(1),cy=+(y+h*l*Math.sin(a)).toFixed(1);
        const c=j%4===0?'#c0ce89':j%4===1?'#568962':i>3?'#91b881':'#699768';
        return group(cx,cy,r(.45,1),p('M-4 1Q-2 -4 4 -2Q2 3 -4 1',c),r(-56,56));
      })).join('');
      return f;
    }
    function alder() {
      const crowns=[[-8,-46,11,21],[7,-45,10,14],[6,-63,10,18],[-4,-71,10,17],[0,-83,8,13]];
      return crowns.map(([x,y,w,h],i)=>e(x,y,w,h,['#669075','#8ca565','#8db27b','#7da275','#a5bd7a'][i])).join('')+
        p('M-2 1L-1 -29L1 -77L1 -23L2 1Z','#6b6248')+
        p('M0 -20Q-8 -33 -12 -51M0 -31Q9 -44 12 -57M0 -44L-7 -67','none','#536443',1.4)+
        m(29,i=>group(r(-11,11),r(-85,-37),r(.7,1.18),
          p('M0 0Q-1 -4 5 -7Q5 -2 0 0',['#b8ce85','#63936c','#9db36b','#c0d398','#588462'][i%5]),i%2?-65:0));
    }
    const defs=grad('air',['#fcfdf9','#e4f1ee','#fff9ed'])+
      grad('pool',['#93dae0','#4daebc'])+grad('deep',['#7fc7d3','#479ead','#307886'])+
      grad('barrel',['#5ca89b','#267b73'])+
      patterned('soil',54,32,'#ecddc4',dots(12,54,32,'#b6a68c')+
        p('M3 17l7 -1m15 12l4 -2m9 -19q4 1 9 -1M5 25l4 1','none','#d0b998',1))+
      patterned('rich',42,24,'#c39b70',dots(20,42,24,'#846841')+
        p('M3 10l4 -2M22 16l6 -2m4 -9l4 1M10 21l5 -1','none','#f6daad',1.3))+
      patterned('sand',28,18,'#dcca9f',dots(18,28,18,'#9f835c'))+
      patterned('rock',49,26,'#c7bba8',m(3,i=>m(4,j=>stone(6+j*12+(i%2?2:0),4+i*8,r(.86,1.12),i*4+j))))+
      patterned('ash',14,14,'#c8ccbe',p('M-7 7L7 -7M0 14L14 0M7 21L21 7','none','#909b94',.7))+
      patterned('brick',27,15,'#f6efdb',p('M0 0H27M0 7.5H27M12 0V7.5M0 7.5V15','none','#e4d8c1',.7))+
      symbol('grass',grasses(0))+symbol('reed',grasses(1))+symbol('flowers',grasses(2))+symbol('tree',tree())+symbol('alder',alder())+
      patterned('earth',124,58,'none',
        p('M9 32Q35 27 53 33T116 31M29 12Q46 16 65 10M76 49Q93 46 100 48','none','#cfae80',.8)+
        e(18,26,4,1.7,'#c4ae87')+e(24,25,1.6,.9,'#c4ae87')+
        e(99,15,2.6,1.1,'#c4ae87')+e(55,44,2.4,1.2,'#bda17d'))+
      symbol('roots',p('M0 0Q-2 9 -9 14L-12 20M-4 9L-13 9M0 0Q0 8 2 15L0 21M2 14L8 21M1 0L9 11L13 13M7 9L12 7','none','#886949',.85))+
      symbol('blades',m(8,i=>p(`M${i*2} 0l${r(-3,3)} ${r(-5,-2)}`,'none',i%2?'#709058':'#8a9a56',1.2)));
    let art='',top=[],bottom=[];
    function arrow(d,color=blue,broken=false,w=2.6) {
      const pts=d.match(/[-+]?\d*\.?\d+/g).map(Number), [a,c,x,y]=pts.slice(-4);
      const theta=Math.atan2(y-c,x-a)*180/Math.PI;
      return p(d,'none',white,w+2.1,'opacity=".92"')+
        p(d,'none',color,w,broken?'stroke-dasharray="4 4"':'')+
        group(x,y,w/2.65,p('M-6 -4.5L1 0L-6 4.5','none',white,4.5)+p('M-6 -4.5L1 0L-6 4.5','none',color,2.65),theta);
    }
    function root(x,y,s=.78){return use('roots',x,y,s);}
    function plants(x,y,n,gap=15,s=1,kind='grass'){
      return m(n,i=>use(kind,x+i*gap,y,r(.7,1.15)*s));
    }
    function lawn(x,y,w,dy=0){
      return p(`M${x} ${y}l${w} ${dy}`,'none','#577b44',3)+
        m(Math.floor(w/14),i=>use('blades',x+14*i,y+dy*14*i/w,r(.75,1.03)));
    }
    function soak(x,y,n=3,spacing=51,h=20) {
      return m(n,i=>arrow(`M${x+i*spacing} ${y}L${x+i*spacing} ${y+h}`,teal,true,2));
    }
    function splash(x,y,n){
      return m(n,i=>stone(x+i*9,y-r(0,2),r(.8,1.3),i));
    }
    function rain(x,y,w,h) {
      return m(Math.floor(w*h/210),i=>{
        const a=r(x,x+w),c=r(y,y+h-7);
        return p(`M${a} ${c}l-3 7`,'none',i%2?'#7bb3c4':'#a0c5d0',1.25);});
    }
    function pool(d,x1,x2,y,deep=false){
      return p(d,deep?'@deep':'@pool',null,1,'opacity=".83"')+
        p(`M${x1} ${y}H${x2}`,'none','#267d92',1.3)+
        m(Math.floor((x2-x1)/30),i=>p(`M${x1+14+i*29} ${y+3+i%2*3}h${r(5,16)}`,'none','#e4ffff',1.25));
    }
    function ground(line,f='@soil'){
      const d=`M10 ${line}V244H10Z`;
      return p(d,f,'#a69576',1)+p(d,'@earth',null,1,'opacity=".52"');
    }
    function road(x,y,w,h=12){
      return b(x,y+h,w,11,'@rock',edge,.75)+b(x,y,w,h,'@ash',edge,1)+
        b(x,y-2,w,4,'#88928a',edge,.9)+b(x,y-2,w*.46,1,'#f6ebbf');
    }
    function pipe(d,size=12,perforated=false){
      return p(d,'none','#52645d',size+2)+p(d,'none','#e6ebe6',size)+
        p(d,'none','#91c5c8',Math.max(2,size-5))+(perforated?p(d,'none','#344e49',1.4,'stroke-dasharray="2 6"'):'');
    }
    function grate(x,y,w=27){
      return b(x-w*.5,y,w,5,'#536865','#354c4b',.9,1)+
        m(Math.floor((w-4)/5),i=>b(x-w*.5+3+i*5,y+1,3,2.5,'#d8e1d7'));
    }
    function riser(x,topY,baseY,flow=true){
      return pipe(`M${x} ${topY+6}V${baseY-9}q0 9 9 9H543`,16)+grate(x,topY)+
        (flow?arrow(`M${x} ${topY+10}V${baseY-7}Q${x} ${baseY} ${x+9} ${baseY}L531 ${baseY}`,gold,false,2.2):'');
    }
    function curb(x,y){
      return b(x,y,15,21,'#f0eee3',edge,.9,1)+p(`M${x+2} ${y+5}h11`,'none','#949389',.9);
    }
    function bench(x,y,scale=1) {
      return group(x,y,scale,p('M-18 0V-25M17 0V-25M-22 -11H22','none','#5b635d',2)+
        b(-22,-25,44,8,'#d5a26e',edge,.9,1)+b(-24,-13,48,4,'#b88753',edge,.9,1)+
        p('M-20 -21H20','none','#946836',.7));
    }
    function house(y=167){
      return b(10,79,125,y-79,'@brick','#6b7770',1)+
        p('M10 80L49 51L141 80Z','#f8f4ea','#6b7770')+
        p('M10 73L48 45L145 76L142 83L49 54L10 83Z','#72857c',dark,1.2)+
        p('M52 48L140 76','none','#f8ebce',1.3)+
        b(10,y-9,125,9,'#c9c7b7',edge,.9)+
        m(2,i=>group(24+i*52,93,1,b(0,0,31,32,'#eaf4f0',dark,1)+b(3,3,25,26,'#acc9c7')+
          p('M4 19L19 4M13 28L27 14','none','#d7e8de',2)+p('M16 2V30M1 13H30','none','#708f8c',1)+
          b(-3,32,37,3,'#f9f1dc',edge,.8)))+
        b(136,78,15,5,'#cededa','#45625f',1,2)+arrow('M73 48L132 69',blue,false,2.2);
    }
    function facade(x,y,w,h){
      return b(x,y,w,h,'#dce9e3')+b(x,y,w,2,'#cadcd4')+
        m(Math.floor((w-4)/9),i=>m(Math.floor(h/11)-1,j=>b(x+4+i*9,y+6+j*10,4,5,'#f3f8f1')));
    }
    function back(){
      return b(0,0,560,300,'#fff')+
        b(10,41,540,201,'@air',null,1,6)+
        g(facade(17,85,35,76)+facade(53,63,40,80)+facade(94,86,32,58)+facade(414,73,37,72)+
          facade(452,85,25,72)+facade(478,60,51,90)+facade(530,93,19,74),'opacity=".69"')+
        p('M10 112Q75 94 141 103Q206 111 273 101Q334 91 413 106Q473 116 550 101V242H10Z','#e1ecde')+
        m(28,i=>e(21+i*19.15,111,r(8,18),r(6,22),i%3===0?'#cedfcf':'#d4e5d7'))+
        p('M10 116Q122 104 223 112T418 111Q495 107 550 118V240H10Z','#d0e2cd');
    }
    function legend() {
      return top.map(([zh,enText],i)=>{
        const x=[17,202,384][i],color=[blue,teal,gold][i];
        return b(x,12,20,20,color,null,1,10)+label(x+10,26,String(i+1),white,'middle',12,650)+
          label(x+27,27,L(zh,enText),color,'start',13.3,620);
      }).join('')+bottom.map(([zh,enText,x,y],i)=>{
        const cx=Math.max([85,249,430][i],Math.min(x,[124,315,475][i]));
        const mid=261-Math.min(15,Math.abs(cx-x)*.85);
        const d=`M${x} ${y}V${mid}L${cx} 261V266`;
        return p(d,'none',white,2.8,'opacity=".91"')+p(d,'none','#546a61',.95)+
          e(x,y,2.6,2.6,ink,white,1.15)+label(cx,283,L(zh,enText),ink,'middle',13,540);
      }).join('');
    }
    function notes(head,feet){top=head;bottom=feet;}
    switch(key){
      case 'bio':{
        notes([['道路径流','Street runoff'],['滞留与过滤','Pond and filter'],['高水位溢流','High-level overflow']],
          [['配制滤土','Engineered soil',177,170],['蓄水碎石层','Gravel storage',271,202],['可选盲管','Optional underdrain',446,217]]);
        const grade='111H112L159 139Q164 143 180 143H376Q391 142 401 129L435 104H550';
        art=ground(grade)+
          p('M130 124L166 143H388L418 116V224H130Z','@rock',edge)+
          p('M130 122L165 140H390L418 117V194H130Z','@sand',edge)+
          p('M130 122L165 139H389L418 117V184H130Z','@rich',edge)+
          p('M129 121L158 137Q168 140 188 140H380L417 118V128L389 149H170Q155 149 129 128Z','#916a42','#69563b',.9)+
          road(10,106,98,13)+curb(107,106)+splash(127,122,3)+splash(148,133,5)+
          lawn(431,104,119)+use('alder',446,103,.59)+plants(456,104,3,13,.75)+bench(506,102,.8)+
          pool('M131 118H416L382 142H171Q160 141 131 118Z',131,416,118)+
          root(258,143,1.4)+root(277,143,1.35)+root(333,141,.84)+root(203,143,.88)+
          use('tree',266,141,.91)+plants(185,142,4,18,.82)+plants(286,141,5,17,.85)+
          use('flowers',195,140,.94)+use('flowers',329,139,.93)+use('grass',379,139,.78)+
          pipe('M197 215H543',9,true)+arrow('M348 215L530 215',teal,false,2.1)+
          riser(398,116,174)+rain(28,48,98,38)+
          arrow('M29 95Q80 95 110 96Q129 98 149 116',blue)+
          arrow('M222 127L222 191',teal,true)+arrow('M357 126L357 191',teal,true)+
          arrow('M365 111Q388 106 397 114',gold,false,2.1);
        break;
      }
      case 'garden':{
        notes([['屋面来水','Roof runoff'],['短时积水','Brief ponding'],['草坡溢流','Grassed spillway']],
          [['散水卵石','Splash apron',189,155],['种植土','Planting soil',267,185],['向原土下渗','Soak into subsoil',418,208]]);
        art=ground('135H143L217 166H381Q400 165 424 145Q438 135 467 141L550 156')+
          p('M147 136Q199 156 220 164H377Q397 163 424 142L442 137Q429 176 393 199Q299 210 208 196Q178 187 147 136Z','@rich',edge)+
          house(135)+pipe('M144 85V107Q144 115 153 115H175',8)+
          splash(162,146,4)+splash(192,157,4)+
          lawn(454,139,95,17)+pool('M158 139H440Q415 156 393 164L375 166H218Z',158,440,139)+
          p('M181 152L210 161L223 165M168 146L196 155','none','#9f8352',2.5)+
          use('tree',354,164,1.05)+root(352,164,1.55)+
          m(6,i=>root(233+24*i,164,.9))+plants(221,165,10,17,1)+
          use('reed',235,164,1.04)+use('flowers',286,165,1.21)+use('flowers',378,163,1.02)+
          use('grass',416,150,.8)+use('alder',492,145,.94)+use('alder',518,151,.74)+plants(478,144,2,13,.55)+rain(159,47,91,50)+
          arrow('M144 91V107Q144 115 156 115Q177 115 190 136',blue,false,2.2)+
          arrow('M241 145L241 207',teal,true)+arrow('M315 143L315 212',teal,true)+
          arrow('M389 167L389 222',teal,true,2.2)+
          arrow('M407 133Q440 126 470 131L532 142',gold);
        break;
      }
      case 'roof':{
        notes([['屋面降雨','Rain on roof'],['蓄水与蒸散','Store and transpire'],['应急溢流','Overflow scupper']],
          [['轻质基质','Growing medium',157,146],['蓄排水层','Drainage cells',280,168],['防水层','Waterproofing',386,181]]);
        art=b(10,190,445,54,'#f5f1e5')+
          m(5,i=>group(18+89*i,204,1,b(0,0,72,40,'#b2d2d2','#65807a',1)+
            p('M1 21H71M35 1V40','none','#edf1e9',2.5)+p('M7 34L32 9M41 29L56 14','none','#d8e9e2',2.3)))+
          b(10,183,460,17,'@ash',edge,1.1)+b(10,102,19,89,'@ash',edge)+b(453,100,17,144,'@ash',edge)+
          b(26,177,427,6,'#365456')+p('M27 108V180H453V107','none','#344e52',3.4)+
          b(28,157,425,19,'#e5e3ca','#596259',.9)+
          m(16,i=>group(30+26*i,157,1,
            p('M0 2H4L7 15H19L22 2H26','none','#495e5c',1.9)+p('M7 6H20L18 14H8Z','#65b6c4')))+
          b(29,122,350,35,'@rich',edge,.9)+b(379,122,73,35,'@rock',edge)+
          b(29,155,351,3,'#f9e8ca','#6e7054',.85)+
          pipe('M420 158V239',16)+b(409,124,22,34,'#dde0d6',dark)+
          m(5,i=>p(`M411 ${128+i*6}h18`,'none','#648884',1.6))+grate(420,118,34)+
          m(12,i=>root(46+i*28,122,.9))+lawn(29,120,347)+
          plants(44,121,17,19,.88)+plants(70,120,7,43,.72,'flowers')+
          rain(41,50,138,41)+arrow('M63 54L48 96',blue)+arrow('M151 63L138 103',blue)+
          arrow('M210 109L210 168',teal,true)+arrow('M248 95Q241 82 251 75L256 60',teal,true)+
          arrow('M306 93Q297 78 305 73L310 56',teal,true)+
          arrow('M305 168H406Q420 168 420 179L420 231',teal,false,2.25)+
          pipe('M449 118H495V239',11)+arrow('M439 118H485Q495 118 495 127L495 210',gold,false,2.45);
        break;
      }
      case 'paving':{
        notes([['地面来水','Surface runoff'],['铺装缝隙进水','Water enters joints'],['超量旁排','Excess bypass']],
          [['开级配垫层','Open bedding',130,141],['碎石蓄水','Gravel storage',280,178],['原土下渗','Soil infiltration',414,224]]);
        art=ground('112H550')+b(86,110,350,97,'@rock',edge)+
          b(87,170,348,36,water,null,1,0,'opacity=".45"')+
          p('M88 170H435','none','#367f8e',1,dash)+b(86,125,350,22,'@sand',edge)+
          b(86,106,350,24,'#9ca68f',edge)+
          m(10,i=>group(88+i*35,105,1,
            p('M0 22V3L3 0H27L30 3V22Z',i%2?'#cfc6b3':'#e6decb',edge,1)+
            p('M3 3H26','none','#faf3e1',1.4)+b(31,2,3,20,'#abc4b6')))+
          lawn(11,109,75,-3)+road(436,108,114,12)+lawn(476,106,73,-1)+plants(29,109,3,17,.8)+use('tree',519,105,.58)+use('alder',489,105,.58)+
          bench(269,105,1.2)+
          riser(456,105,162)+rain(95,46,114,44)+
          arrow('M31 91L111 96',blue)+arrow('M121 99L121 158',teal)+
          arrow('M227 99L227 157',teal)+arrow('M331 99L331 160',teal)+
          arrow('M365 95L454 99',gold)+soak(174,193,3,77,41);
        break;
      }
      case 'trench':{
        notes([['草带预处理','Grass prefilter'],['碎石孔隙暂存','Store in gravel voids'],['满后溢流','Overflow']],
          [['透水隔离层','Filter fabric',163,172],['碎石填料','Clean aggregate',277,179],['观察井','Observation well',354,204]]);
        art=ground('102L160 121H386L414 113L550 108')+road(10,100,79)+
          p('M159 115H387V217H159Z','@rock',edge,1)+
          p('M159 118V217H387V118','none','#fcfbf2',3.5)+p('M159 117V217H387V117','none','#4e6e62',1.5,dash)+
          b(161,155,224,60,'#83c6ce',null,1,0,'opacity=".6"')+p('M162 155H385','none',blue,1.1,dash)+
          splash(159,115,26)+lawn(89,102,69,14)+lawn(417,111,131,-4)+plants(109,106,3,16,.62)+
          plants(478,110,3,22,.88)+use('tree',501,109,.63)+root(500,109,1.2)+
          b(347,93,15,117,'#e1e8db','#54695e',1.2,1)+b(350,156,9,52,'#97c9cc')+
          b(344,90,21,6,'#7b8b84',dark,1,1)+m(9,i=>p(`M348 ${139+i*8}h4m6 0h4`,'none','#576f65',1.3))+
          riser(419,109,175)+rain(34,47,99,37)+
          arrow('M24 87Q85 84 163 103L186 110',blue)+
          arrow('M215 103L215 158',teal)+arrow('M296 103L296 160',teal)+soak(216,202,2,99,34)+
          arrow('M369 103Q389 98 415 103',gold);
        break;
      }
      case 'swale':{
        notes([['汇入草沟','Runoff enters'],['沿坡缓流','Slow flow downhill'],['接下游','To downstream']],
          [['草根过滤','Grass roots',111,138],['可选拦水坎','Optional check dam',262,149],['原土下渗','Soil infiltration',430,202]]);
        art=ground('103L550 189')+
          p('M10 103L550 189V211L10 123Z','@rich',edge)+
          lawn(12,103,531,85)+
          m(15,i=>root(25+i*35,105+i*5.6,.92))+
          use('alder',59,110,.69)+use('alder',85,114,.6)+use('tree',457,172,1.1)+
          pool('M96 117H254L250 142Z',96,254,117)+
          pool('M284 147H407L404 166Z',284,407,147)+
          p('M12 99L104 115L250 116L279 145L401 146L425 161L548 183','none','#509eb0',2)+
          m(2,i=>group(256+150*i,143+i*24,1,p('M-15 0L-5 -27H4L17 5Z','@rock',edge)+splash(-6,-25,2)+splash(-15,-3,4)))+
          plants(45,107,2,21,.75)+plants(127,121,2,16,.74)+plants(193,135,2,19,.73)+use('flowers',193,136,.95)+
          plants(309,153,2,16,.75)+plants(360,160,2,21,.85)+plants(470,177,3,22,.75)+
          rain(99,49,95,39)+arrow('M27 85Q76 94 124 100',blue)+
          arrow('M159 104Q203 106 242 106',teal)+arrow('M268 112Q288 140 388 137',teal)+
          arrow('M418 132Q447 151 534 165',gold)+
          arrow('M159 122L159 171',teal,true,2)+arrow('M344 153L344 202',teal,true,2);
        break;
      }
      case 'barrel':{
        notes([['落水管进水','Roof downspout'],['封闭储水','Covered storage'],['溢流至绿地','Spill to garden']],
          [['桶底支座','Raised base',216,199],['取水龙头','Draw-off tap',342,165],['散水防冲刷','Splash apron',446,215]]);
        art=ground('207H371Q405 206 425 217Q475 227 550 209')+house(208)+
          b(201,182,120,25,'@ash',edge)+
          pipe('M144 82Q144 90 155 90H219Q227 90 227 98V110',10)+
          p('M197 108Q197 100 205 100H313Q322 100 322 108V174Q321 184 314 184H205Q197 184 197 174Z','@barrel',dark,1.6)+
          b(195,98,129,9,'#285b54',dark,1,3)+b(209,110,99,64,'#e2f4ee',dark,.9,5)+
          pool('M210 125H307V170Q307 174 302 174H215Q210 174 210 169Z',210,307,125,true)+
          m(3,i=>p(`M213 ${133+i*14}h10`,'none','#edf6ed',1.3))+
          pipe('M312 124H387V180Q387 191 397 191H428',9)+b(219,97,16,9,'#455c53',dark,.6)+
          pipe('M311 161H349V168',6)+p('M337 151v7M332 151h10','none',dark,3)+
          p('M335 183H366L362 205H339Z','#c6d6c6',dark,1.1)+p('M336 184Q350 161 365 184','none',dark,1)+
          b(339,188,23,4,'#74b6c2')+splash(423,216,6)+
          use('tree',478,217,1.36)+use('alder',522,214,1.18)+
          plants(473,218,4,20,1.1)+use('flowers',509,215,1.12)+root(492,218,1.08)+
          arrow('M151 90H219Q227 90 227 98L227 115',blue,false,2)+
          arrow('M260 117L260 161',teal,true)+arrow('M309 161H345Q349 161 349 165L349 181',teal,false,2)+
          arrow('M302 124H379Q387 124 387 134V175Q387 191 403 191L439 202',gold,false,2.3);
        break;
      }
      case 'disconnect':{
        notes([['屋面汇水','Roof runoff'],['断接散排','Spread on lawn'],['余水安全外排','Safe overflow']],
          [['原接口封堵','Capped connection',153,189],['卵石消能','Stone apron',253,177],['绿地入渗','Lawn infiltration',410,206]]);
        art=ground('155H144L250 177L550 193')+house(155)+
          p('M195 166L550 193V217L205 189Z','@rich',edge)+lawn(261,173,287,19)+
          pipe('M144 84V124Q144 135 154 135H209',10)+
          pipe('M151 170V208H18',10)+b(141,164,20,9,'#758077',dark,.9,2)+
          p('M144 147L157 159M157 147L144 159','none','#ae4f32',2)+
          p('M167 161L242 173L267 174L261 184L173 170Z','@rock',edge)+
          splash(181,162,4)+splash(216,169,5)+
          use('tree',463,186,1.28)+root(464,186,1.32)+
          plants(429,185,3,14,.94)+use('flowers',479,187,1.03)+plants(509,191,2,18,.8)+
          riser(523,189,224,false)+rain(170,52,121,52)+
          arrow('M144 88V124Q144 135 157 135L208 135',blue,false,2.3)+
          arrow('M211 138Q236 164 271 164L392 170',teal)+
          arrow('M296 175L296 220',teal,true,2.1)+arrow('M371 179L371 225',teal,true,2.1)+
          arrow('M405 171Q472 172 521 185',gold);
        break;
      }
      case 'landscape':{
        notes([['地表漫流','Sheet flow'],['绿地浅蓄','Shallow storage'],['溢流井排水','Overflow inlet']],
          [['缓坡衔接','Side slope',151,151],['低洼草坪','Lowered lawn',284,176],['溢流井','Raised inlet',407,205]]);
        art=ground('110H106C160 110 155 174 229 174H343Q386 174 444 118H550')+
          p('M102 108C160 109 157 172 229 172H344Q386 172 444 116H550V132H451Q393 191 344 191H230Q183 191 151 157L101 123Z','@rich',edge)+
          road(10,108,95)+curb(99,107)+bench(58,105,.95)+
          lawn(187,163,38,8)+lawn(223,172,126)+lawn(348,172,42,-13)+lawn(444,116,105)+
          use('tree',484,116,.71)+use('alder',520,114,.58)+root(484,117,1.5)+plants(499,116,3,18,.76)+
          p('M109 109C153 110 157 170 227 171H346Q391 170 443 116','none','#638044',3.3)+
          pool('M156 134H425Q389 171 345 171H227Q179 168 156 134Z',156,425,134)+
          m(12,i=>use('blades',215+i*12,172,.7))+plants(157,141,2,14,.7)+use('grass',390,158,.85)+
          riser(407,131,209)+rain(188,54,168,57)+arrow('M25 96H105Q135 97 165 131',blue)+
          arrow('M218 144L218 198',teal,true,2.3)+arrow('M336 146L336 201',teal,true,2.3)+
          arrow('M354 126L404 126',gold,false,2.1);
        break;
      }
      case 'deseal':{
        notes([['铺装汇水','Paved runoff'],['松土复绿','Loosen and plant'],['多余水旁排','Excess bypass']],
          [['保留铺装','Retained paving',75,143],['拆除硬质基层','Base removed',245,156],['松土渗水','Loosened subsoil',398,201]]);
        art=ground('125H116L159 135H390L457 124H550')+road(10,118,110,17)+
          p('M122 122L157 132L386 131L452 123L430 191L407 198L385 193L359 205L336 197L301 203L280 196L248 201L219 195L192 199L166 186Z','@rich',edge)+
          p('M121 120H440M121 150H438','none','#9b5f3f',1.5,'stroke-dasharray="5 5"')+
          m(5,i=>group(142+i*19,114-i%3*11,.95,b(-8,-4,17,8,'#dad8c9',edge,.8,1),-16+i*12))+
          use('tree',307,132,.86)+root(307,132,2)+root(299,133,1.39)+
          lawn(143,132,236)+plants(248,132,10,16,.84)+use('flowers',258,132,.91)+use('flowers',354,131,1.12)+
          lawn(462,123,84)+plants(509,124,2,19,.84)+
          riser(447,120,180)+rain(32,55,87,48)+
          arrow('M19 105L104 106Q128 108 145 129',blue)+
          arrow('M204 132L204 204',teal,true)+arrow('M346 144L346 213',teal,true)+
          arrow('M380 120Q399 110 442 114',gold,false,2.35);
        break;
      }
      case 'pond':{
        notes([['入塘沉淀','Inlet and settling'],['雨时增蓄','Storm storage'],['溢流与控排','Spill and release']],
          [['浅水带','Planted shelf',158,178],['常水区','Permanent pool',280,197],['低位出水口','Low outlet',411,158]]);
        art=ground('95H64L134 174H177C197 174 201 217 235 217H369Q398 216 433 171L476 97H550')+
          p('M67 98L136 173H175C199 171 201 213 235 213H366Q393 216 436 162L481 98','none','#806a4c',5)+
          pool('M116 154H442L422 181Q389 215 369 215H236C202 215 197 173 176 173H134Z',116,442,154,true)+
          p('M84 117H464L442 154H116Z','#9ed8e0',null,1,'opacity=".58"')+
          p('M84 117H464','none',teal,1.5,dash)+
          lawn(11,94,53)+lawn(481,96,68)+use('alder',506,95,.54)+plants(517,95,2,15,.6)+
          pipe('M18 118H99',15)+splash(104,151,3)+splash(117,166,4)+
          plants(148,171,3,12,1.2,'reed')+use('reed',396,192,1.46)+
          use('grass',457,131,.78)+use('flowers',464,116,.8)+
          e(238,154,12,2.6,'#568459',dark,.6)+e(266,154,7,1.6,'#8eaa60',dark,.55)+
          p('M232 153Q225 147 233 148L236 144L240 148L245 148Q243 153 232 153','#f8e9ce','#bb896b',.7)+
          riser(423,115,204)+b(411,153,13,7,'#173f43',white,.8,1)+
          arrow('M23 118L118 118',blue)+arrow('M136 126L136 159',blue,true,2.15)+
          arrow('M196 134Q238 122 273 138L286 141',teal)+
          arrow('M323 134L323 149',teal,false,2.1)+
          arrow('M366 110L417 110',gold)+arrow('M379 159L417 157',gold,false,2.2)+rain(241,49,115,57);
        break;
      }
      case 'detention':{
        notes([['雨水入池','Inlet flow'],['雨时暂存','Temporary storage'],['缓排与溢流','Release and spill']],
          [['进水消能','Inlet protection',144,184],['平时干底','Normally dry floor',264,193],['限流孔','Flow restrictor',391,194]]);
        art=ground('90H71L162 187L390 194L480 94H550')+
          p('M74 94L166 183L389 191L478 93L486 103L396 209L160 202L62 106Z','@rich',edge)+
          lawn(10,90,63)+lawn(479,92,68)+lawn(159,185,230,7)+
          m(7,i=>root(180+29*i,184+i,.58))+
          use('alder',495,92,.47)+use('alder',514,92,.38)+plants(518,93,2,14,.57)+
          p('M99 117H459L389 192L163 185Z','#82c7d7',null,1,'opacity=".34"')+
          p('M99 117H459','none',teal,1.7,dash)+plants(213,187,4,19,.45)+plants(328,191,3,15,.43)+
          pipe('M18 120H108',14)+splash(114,145,2)+splash(126,161,2)+splash(140,174,4)+
          riser(418,114,220)+pipe('M389 191H420',7)+b(390,187,4,9,dark,null,1,1)+
          rain(196,52,149,53)+arrow('M24 120H104Q124 120 143 150',blue)+
          arrow('M180 146Q261 162 331 147L358 141',teal)+
          arrow('M359 180Q384 186 392 191L416 191',gold,false,2)+arrow('M363 109L414 109',gold);
        break;
      }
    }
    const steps=top.concat(bottom).map(([zh,us])=>L(zh,us)).join(L('，',', '));
    return `<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-label="${title}" aria-describedby="${uid}story" width="560" height="300" viewBox="0 0 560 300" style="display:block;width:100%;height:auto" stroke-linejoin="round" stroke-linecap="round" font-family="Segoe UI,Microsoft YaHei UI,Microsoft YaHei,sans-serif"><title>${title}</title><desc id="${uid}story">${steps}.</desc><defs>${defs}</defs>${back()+art+legend()}</svg>`;
  };
}());
