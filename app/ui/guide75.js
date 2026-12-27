// Match visible tasks only. An unrelated modal keeps its own help, even over a matching page.
function guide75(opened,has){
 const shot=(learn,name)=>({page,learn,figure:'read'+name.replaceAll('_','')+'t75'})
 const result=name=>shot('results','cp_'+name)
 const compare=name=>shot('compare','cp_'+name)
 const exhibit=name=>shot('exhibit','ax_'+name)
 const site=name=>shot('site','sz_'+name)
 if(opened){
   if(opened.matches('.cp-dialog')){
     if(has('.cp-danger'))return compare('keep')
     if(has('input'))return compare('name')
   }
   if(has('#cadunit'))return site('dxf')
   if(has('#pvExample'))return exhibit('source')
   if(has('.pv-dialog')&&!opened.querySelector('#pvt-save'))return exhibit('paint')
   if(has('.duo-setup')){
     const alert=opened.querySelector('#duoAlert')
     if(has('#duoAlert')&&/同一份设计|Choose two different designs/i.test(alert.textContent))return exhibit('same')
     if(has('[data-duo=preview]:enabled')&&!has('#duoAlert'))return exhibit('ready')
     if(opened.querySelectorAll('.duo-package .duo-key span').length<2)return exhibit('slots')
   }
   return null
 }
 const q=selector=>document.querySelector(selector)
 if(q('#pop:not([hidden])'))return null
 if(page==='results'){
   const tab=q('.rs-tabs [aria-pressed=true]')?.dataset.tab
   if(tab==='line'&&q('.rs-side details[open] .rs-range')&&!q('.rs-match'))return result('range')
   if(tab==='table'){
     const mode=q('.rs-mode')?.value
     if(mode==='objects')return result('order')
     if(mode==='bars')return result('bars')
   }
   if(tab==='event')return result(Number(q('.rs-gap')?.value)>0?'merge':'event')
   if(['stats','freq','scatter'].includes(tab))return result(tab)
 }
 if(page==='compare'){
   if(q('.cp-pin'))return compare('pin')
   const cards=document.querySelectorAll('.cp-entry')
   if(cards.length>1&&q('.cp-entry.cp-base'))return compare(cards[0].matches('.cp-base')?'base':'swap')
 }
 if(page==='atlas'&&q('#axlist [data-sheet]')&&!q('#axb:checked')){
   const control=document.activeElement
   if(control?.matches('.ax-fmt input:is([value=pdf],[value=svg],[value=png],[value=psd],[value=native],[value=html]),#axdpi,#axmake'))return exhibit('layers')
   if(q('#axRoute[open]:not([hidden])')||control?.matches('.ax-fmt input,#axpalette,#axlabels,#axboard,#axproof,#axshow,#axverify,#axfolder'))return null
   return exhibit('pages')
 }
 if(page==='site'){
   if(q('#cadLvl'))return site('cadcheck')
   const action=document.activeElement
   if(action?.closest('.st-partform')||action?.matches('[data-st=toggle],[data-st=sync],[data-st=merge],[data-st=storm]'))return null
   const view=q('.st-viewopts select')
   if(view?.value==='peaks')return site(q('.st-stat')?'grouped':'peak')
   if(q('.st-toggle[aria-expanded=true]'))return null
   if(view?.querySelector('option[value=peaks]'))return site('peak')
   if(q('.st-cover'))return site('tools')
   const label=q('.st-model strong')?.textContent.trim()||''
   if(/(?:^|\s)sample\.obj$/i.test(label))return site(Number(q('.st-scale')?.value)===1?'scale':'ratio')
   if(/(?:^|\s)sample\.json$/i.test(label))return site('routes')
 }
 if(page==='map'&&name==='Site.inp'&&q('#tool-select.active')&&!q('#resumePair')&&
    q('#inspector h2')?.textContent.trim()==='S3'&&/^S3\s+[^\r\n]*;SWMM_ZONE=Roof\s*$/m.test(source)){
   if(!q('#timeSlider'))return site('project')
   if(q('#selectedValue strong'))return site('saved')
 }
 return null
}
