window.DesignPair=(()=>{
 let parked=null;
 const available=()=>!!parked&&parked.source===source&&!running;
 const resume=()=>available()&&open('',true);
 async function open(seed='',back=false,startStudy=false){
   const d=$('#dialog');if(d.open)return;
   let busy=false,state,unmount=null,pages=1,closed=false;
   const t=tr;
   const req=(op,extra={})=>api('pair',{op,token:state?.token,...extra});
   const button=(op,title,ic='',cls='',side='')=>`<button type="button" data-duo="${op}" data-pick="${side}" class="${cls}">${ic?icon(ic):''}<span>${title}</span></button>`;
   const project=()=>({text:source,results:!!meta,job:runData?.external?null:meta?.job});
   const prev=back&&parked;
   let restored=null,jump=null,study=null,pairView=null,storyPick=null;
   try{
     if(prev){
       state=prev.state;
       restored=await req('resume',project());
     }else state=await req('start',{handoff:seed});
   }catch(e){toast(e.message,true);return}
   parked=null;
   $('#resumePair')?.remove();
   if(d.open)return;
   const closedDialog=modal(t('对照两版设计','Compare design packages'),
     '<div id="duo"></div><div id="duoAlert" role="status" hidden></div>',t('完成','Done'),false);
   d.classList.add('pair-dialog');
   const root=$('#duo'),note=$('#duoAlert'),ok=$('#ok'),head=d.querySelector('h2');
   head.insertAdjacentHTML('afterbegin',icon('git-compare-arrows'));
   const top=document.createElement('div'),bottom=document.createElement('div');
   head.append(top);bottom.id='duoBottom';d.querySelector('.actions').prepend(bottom);
   const message=(msg='',warn=false)=>{note.textContent=msg;note.hidden=!msg;note.classList.toggle('duo-warn',warn)};
   const place=(side,i)=>{
      const p=state[side],label=i?'B':'A';
      const pick=(op,title,ic,cls='')=>button(op,title,ic,cls,side);
      return `<section class="duo-package"><div class="duo-id"><i>${label}</i>
          <strong>${i?t('修订设计','Proposed design'):t('对照基准','Reference design')}</strong></div>
          <div class="duo-key">
          ${p?`<div>${esc(p.folder)}</div><b>${esc(p.source)}</b>
          <span>${esc(p.key)}　/　${esc(p.count)} ${t('组','groups')}　/　${esc(p.flow)}　·　${p.timed?t('含时序','Time series'):t('仅峰值','Peaks only')}</span>`:
          `<b>${t('选择一套设计文件','Select a design package')}</b>
          <div>Design / Link.json</div>`}</div>
          <div class="duo-choices">
          ${pick('file',p?t('更换清单','Change file'):t('选择清单','Choose file'),'file-code')}
          ${pick('folder',t('选择文件夹','Choose folder'),'folder-open')}
          ${state.last?pick('last',t('刚导出','Latest'),'history'):''}
          </div>
          ${p?.needsInput?`<div class="duo-legacy"><small>${t('此版需核实原 INP','Legacy format. Provide the matching INP.')}</small>${pick('input',t('选择 INP','Choose INP'),'file')}</div>`:''}
       </section>`;
   };
   function setup(){
     unmount?.();unmount=null;message();
     top.innerHTML='';bottom.innerHTML='';
     root.innerHTML=`<div class="duo-setup"><div class="duo-intro">
       <div><small>FLOWLINE　/　A + B</small>
       <h3>${t('改了哪几处，径流变了多少？','Where did surface changes affect runoff?')}</h3>
       <p>${t('选择同一场地、同一场雨的两份三维交接包。只改变不透水率时，可逐区核对局地峰值和不透水面积。','Select two exports for the same site and storm. Compare impervious area and local peak runoff when only impervious percentages changed.')}</p></div>
       <img src="${window.BrooksidePreview}" alt="${t('溪畔示例','Brookside example')}"></div>
       <div class="duo-slots">${place('left',0)}${button('swap',t('交换','Swap'),'git-compare-arrows')}${place('right',1)}</div>
       <p>${t('导出时请勾选 A1 展板，保持相同视角、风格和对象编号。原模型与当前工程不会改变。','Include the A1 poster in each export. Keep view, style and object IDs consistent. Original models and the editor stay unchanged.')}</p>
       </div>`;
     if(state.demo)bottom.innerHTML=button('demo',t('体验溪畔两版设计','Compare Brookside designs'),'box');
     bottom.insertAdjacentHTML('beforeend','<span class="duo-grow"></span>'+button('preview',t('查看改动','Review changes'),'git-compare-arrows','duo-main'));
     $('[data-duo=preview]').disabled=!state.left||!state.right||state.left.needsInput||state.right.needsInput;
     $('[data-duo=swap]').disabled=!state.left&&!state.right;
   }
   function enter(v,initial={}){
     pairView=v;
     unmount?.();root.replaceChildren();
     const view=document.createElement('div');view.id='duoCanvas';root.append(view);
     function modeLabel(time){
       const save=bottom.querySelector('[data-duo=save]');
       if(!save)return;
       save.querySelector('span').textContent=time?t('导出此刻对照','Export this time'):t('导出对照包','Export comparison');
       save.title=time?t('保留所选时刻和分区。勾选 A3 时，过程线图以此刻为准。','Keep this report and zone in the viewer and A3 hydrograph.'):t('过程线图以 B 版系统峰时为准。','Hydrograph uses the B system peak.');
     }
     view.addEventListener('viewmode',e=>modeLabel(e.detail.time));
     unmount=FlowPair(view,v,lang,false,initial);
     top.innerHTML=button('setup',t('重选或交换','Change or swap'),'chevron-left');
     if(v.editor&&!running)top.insertAdjacentHTML('afterbegin',button('map',t('定位工程地图','Locate on map')+' · '+v.editor.side,'pentagon'));
     pages=Math.ceil(v.rows.filter(r=>Math.abs(r.b-r.a)>=1e-9).length/3)+(v.series?1:0);
     bottom.innerHTML=`<label class="duo-file"><input type="checkbox" id="duoPrint" ${pages>0&&pages<=4?'checked':''} ${pages?'':'disabled'}> ${t('同时生成 A3 图纸','Include A3 sheets')} · ${pages} ${t('张',pages===1?'page':'pages')}　PDF / SVG / PSD / PNG</label>
       <div class="duo-grow" id="duoSaved"></div>
       ${v.series?button('study',t('A1 场地展板','A1 board'),'layers'):''}
       ${button('save',t('导出对照包','Export comparison'),'download','duo-main')}`;
     modeLabel(!!initial.time);
   }
   async function run(op,side){
     if(busy||closed)return;
     message();
     if(op==='setup'){setup();return}
     busy=true;d.classList.add('duo-busy');ok.disabled=true;
     try{
       if(op==='study'){
         const focus=unmount.pick(),sample=state.left?.example==='sample'&&state.right?.example==='revision';
         message(sample?t('正在匹配示例改造包并生成展板…','Matching the paint study and preparing the board…'):t('请选择原方案对应的 Paint.json，保留同目录的 Manifest.json。','Choose Paint.json from the original design with its adjacent Manifest.json.'));
         const v=await req('studyOpen',{lang,sample,id:focus.id,index:focus.time?focus.index:null,fromLibrary:startStudy&&sample});
         startStudy=false;
         message();if(!v)return;
         storyPick=focus;unmount?.();unmount=null;
         d.classList.add('fsx-review');
         study=SiteStudy({root,top,bottom,req,button,message,run,initial:v,locale:lang});
         return;
       }
       if(study&&op.startsWith('study')){
         if(await study.handle(op,side)==='back'){
           study.dispose();study=null;d.classList.remove('fsx-review');
           enter(pairView,storyPick);
         }
         return;
       }
       if(op==='map'){
         if(running)return;
         const pick=unmount.pick(),link=await req('map',{...project(),id:pick.id});
         if(running)return;
         jump={pick,link};
         ok.disabled=false;ok.click();return;
       }
       if(op==='reveal'){await req('reveal');return}
       if(op==='save'){
         message(t('请选择保存位置，软件会新建独立文件夹。正在准备离线对照页和图表…','Choose a destination. Preparing a new folder with the viewer and data…'));
         const pinned=unmount.pick();
         const v=await req('export',{lang,plates:$('#duoPrint').checked,focus:pinned.time?pinned:null});
         message();if(!v)return;
         $('#duoSaved').innerHTML=button('reveal',t('打开文件夹','Open folder')+' · '+v.files.length,'folder-open');
         message(t('已生成 ','Saved ')+v.folder+'　/　Compare.html · Changes.csv'+(v.files.includes('Hydrographs.csv')?' · Hydrographs.csv':''));return;
       }
       if(op!=='preview'){
         message(t('正在核对交接文件…','Checking the package…'));
         const v=await req(op,{side});message();
         if(!v)return;
         state=v;setup();
         if(op!=='demo')return;
       }
       message(t('正在核对场地、模拟条件、分区坐标和轴测视角…','Checking geometry, simulation settings, area and camera alignment…'));
       const v=await req('preview',project());message();enter(v);
     }catch(e){message(e.message,true)}
     finally{busy=false;ok.disabled=false;d.classList.remove('duo-busy')}
   }
   const click=e=>{const b=e.target.closest('[data-duo]');if(b)run(b.dataset.duo,b.dataset.pick)};
   d.addEventListener('click',click);
   const cancel=d.oncancel;d.oncancel=e=>{if(busy)e.preventDefault();else cancel(e)};
   if(restored){
     const i=restored.editor.clock?cart.index:prev.pick.index;
     enter(restored,{id:cart.selected()||prev.pick.id,time:!!restored.series&&(prev.pick.time||restored.editor.clock),index:i,mode:prev.pick.mode});
   }else setup();
   if(seed&&state.left?.example&&state.demo){
     await run(state.left.example==='sample'?'revision':'sample','right');
     if(state.left?.example==='revision')await run('swap');
   }
   if(startStudy&&state.demo){
     await run('demo');if(unmount)await run('study');
   }
   try{await closedDialog}finally{
     closed=true;d.removeEventListener('click',click);unmount?.();study?.dispose();d.classList.remove('fsx-review');
     d.classList.remove('pair-dialog','duo-busy');d.oncancel=null;
     if(jump){
        const {pick,link}=jump;
        parked={state,pick,source};
        navigate('map');
        if(!cart.locate(pick.id,link.clock?pick.index:null))toast(t('未找到选区','Zone not found'),true);
        else if(pick.time&&!link.clock)toast(t('已定位分区。运行当前工程后即可同步时刻。','Located the zone. Run this model to sync time.'));
     }else await req('clear');
   }
 }
 return {open,resume,available};
})();
