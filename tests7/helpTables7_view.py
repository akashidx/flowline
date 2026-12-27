"""Read only CHM text. Never navigate to or execute the help pages.
Render our own offline table in a private WebView2 component using the workspace CSS.
Run ../py7/Scripts/python.exe -B -X utf8 tests7/helpTables7_view.py --preview
"""
from pathlib import Path
import html, re, json, sys
import map7_view as host
from map7_view import UI,ROOT,read

def references(p):
    # Number the HHC nodes including the two non-leaf branches.
    entries=re.findall(r'<li>\s*<object.*?</object>',(p/'epaswmm5.hhc').read_text('cp1252'),re.I|re.S)
    assert len(entries)==304
    sources={}
    def plain(s):
        return re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]+>','',s))).strip()
    for n in range(181,197):
        ref=re.search(r'name="Local" value="([^"]+)"',entries[n-1])
        if not ref:
            assert n in (181,184)
            continue
        assert re.fullmatch(r'[a-zA-Z0-9_]+\.htm',ref[1])
        body=(p/ref[1]).read_text('cp1252')
        cells=[[plain(v) for v in re.findall(r'<t[dh]\b[^>]*>(.*?)</t[dh]>',tr,re.I|re.S)] for tr in re.findall(r'<tr\b[^>]*>(.*?)</tr>',body,re.I|re.S)]
        outside=[plain(x) for x in re.findall(r'<p\b[^>]*>(.*?)</p>',re.sub(r'<table.*?</table>','',body,flags=re.I|re.S),re.I|re.S)]
        if n in (182,183):
            assert len(cells)==28
        elif n==185:sources[n]=[r[1:] for r in cells[2:]]
        elif n==186:sources[n]=[r[1:] for r in cells if len(r)==5 and r[1].isnumeric()]
        elif n==187:sources[n]=[[r[-1]] for r in cells[2:]]
        elif n==188:sources[n]=[[r[-1].replace(' inches','')] for r in cells[1:]]
        elif n in (189,190,191,192):sources[n]=[[r[1]] for r in cells[2:] if r[1]]
        elif n==193:sources[n]=[[item.split(' ')[0]] for item in outside if re.match(r'^\d+ ', item)]
        elif n==194:sources[n]=[[x] for x in outside if re.fullmatch(r'0\.\d+',x)]
        else:
            sources[n]=[r for r in cells if r[0].isnumeric()]
            assert all(abs(float(x)*25.4-float(m))<0.501 and abs(float(y)*25.4-float(k))<0.501 for _,x,y,m,k in sources[n])
    arch=json.loads(read(UI/'arch7.js').split('const TABLE=')[1].split(';')[0])
    assert len(arch)==len(sources[196])==102
    for (code,x,y,m,n),r in zip(sources[196],arch):
        assert int(code)==r[0]
        for original,metres,feet in ((float(x),r[1],r[4]),(float(y),r[2],r[5])):
            assert abs(original/12-feet)<=.0052 and abs(original*.0254-metres)<=.0052
    return sources

CHECK=r"""
window.testMap=async function(lang,show){
 let count=0,verified=0,current=0;
 const assert=(x,message)=>{if(!x||problem.length)throw Error([current,count,message,...problem].join(' '));count++};
 window.lang=lang;
 const dialog=document.createElement('dialog');
 dialog.id='f7';dialog.innerHTML='<div class="f7top"></div><div class="f7main"><aside class="f7nav"></aside><main class="f7pane"><div class="f7view"></div></main></div><div class="f7bottom"></div>';
 document.body.append(dialog);dialog.showModal();
 const v=dialog.querySelector('.f7view'),f=s=>v.querySelector(s),all=s=>[...v.querySelectorAll(s)];
 const sizes=[2,27,27,12,11,20,4,4,18,12,11,10,57,22,23,102];
 const norm=s=>s.replace(/–/g,'-');
 const run=(n)=>{
    current=n;
    const out=HelpTables7.render(v,n),rows=all('tbody tr').map(r=>[...r.cells].map(c=>c.textContent)),width=all('thead th').length;
    assert(out.number===n&&out.rows===sizes[n-181]&&rows.length===out.rows,'wrong row count '+out.rows);
    assert(rows.every(r=>r.length===width&&r.every(s=>s.length&&!/undefined|null|\|/.test(s))),'missing cell');
    assert(!f('a,form,script,iframe,img')&&f('.ht7cite').textContent.includes('5.1.010'),'read only');
    if(lang==='en')assert(!/[\u4e00-\u9fff]/.test(v.innerText),'Chinese leaked into EN');
    if(n>=185){
       const ref=expected[n];assert(ref.length===out.rows,'source rows '+ref.length);
       ref.forEach((a,i)=>{
         const r=rows[i],x=n===193?[r[0]]:n===196?[r[0],...r.slice(2)]:n===192?[r[2]]:n===188?[r[1]]:r.slice(-a.length);
         assert(a.join(' ')===norm(x.join(' ')), n+'/'+i+' '+a+' vs '+x);
         verified+=a.length
       })
    }
    if(n===182||n===183){
       assert(rows[0][1]===(n===182?'ac':'ha'),'catchment units');
       assert(rows[13][1].includes(n===182?'MGD':'LPS'),'flow units');
       assert(rows[6][1]==='1/d'&&rows[5][1]==='1/h','decay')
    }
    for(const node of [v,v.parentNode,f('.ht7nav'),f('.ht7frame')]){
       assert(node.scrollWidth<=node.clientWidth+1,'width overflow '+node.className+' '+node.scrollWidth+'/'+node.clientWidth)
    }
 };
 for(let i=181;i<=196;i++)run(i);
 const input=f('input');
 input.value='#79';input.dispatchEvent(new Event('input'));
 assert(all('tbody tr').length===1&&f('td').textContent==='79'&&f('tbody').textContent.includes('2845'),'arch search');
 input.value='#879';input.dispatchEvent(new Event('input'));assert(f('output').textContent==='0 / 102','empty results');
 f('.ht7bottom button').click();assert(f('select').value==='184','section index');
 f('tbody button').click();assert(f('select').value==='185','jump');
 f('select').value='193';f('select').dispatchEvent(new Event('change'));
 assert(f('.ht7note').textContent.includes('8.4')&&all('tbody tr').length===57,'culvert note');
 f('[data-ht7="194"]').click();assert(f('select').value==='194','next');
 f('[data-ht7="193"]').click();assert(f('select').value==='193','previous');
 assert(HelpTables7.render(v).number===181&&HelpTables7.render(v,197).number===181,'fallback');
 run(Number(show));await new Promise(r=>setTimeout(r,60));
 window.results7={lang,show,count,tables:sizes.length,rows:sizes.reduce((a,b)=>a+b),numericCells:verified-((expected[+show]||[]).flat().length)}
}
"""
def page():
    # The help is read as text only above. The WebView is offline and receives numeric arrays, not source HTML.
    css=read(UI/'workspace7.css')
    return """<!doctype html><html><head><meta charset="utf-8">
    <meta http-equiv="Content-Security-Policy" content="default-src 'none';style-src 'unsafe-inline';script-src 'unsafe-inline';connect-src 'none'">
    <style>body{margin:0}"""+css+"""</style></head><body><script>
    window.problem=[];addEventListener('error',e=>problem.push(e.message));
    const tr=(a,b)=>window.lang==='zh'?a:b;
    const expected="""+json.dumps(values).replace('<',r'\u003c')+';\n'+read(UI/'helpTables7.js')+'\n'+CHECK+'</script></body></html>'
if __name__=='__main__':
    values=references(ROOT.parents[1]/'help51-arartxhe/epaswmm5')
    host.test(n=2,prefix='help-table-',cases=[('zh',1260,835,'185'),('en',940,685,'196')],source_factory=page)
