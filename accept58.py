"""Cross-check paired storm inputs, reference counts, excluded cards, editable artwork and both example CSV units."""
from pathlib import Path
import sys,hashlib,csv,json,math
w=Path(__file__).resolve().parent
sys.path[:0]=[str(w/'app'),str(w/'testdeps'),str(w/'blend56')]
import storm_events as rain
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.file_digest(p.open('rb'),'sha256').hexdigest()
def verify(studio,art=False):
    chosen=studio/'StormStudy'
    src=(chosen/'00-Reference.inp').read_text('utf8')
    profile=rain.inspect(src)
    assert profile['n']==12 and profile['step_s']==600 and profile['dry_tail_s']==7200
    csvs=[rain.parse_csv((studio/'StormCSV'/('example_'+k+'.csv')).read_text('utf-8-sig'),profile)for k in ('mm','mm_h')]
    assert csvs[0]==csvs[1] and math.isclose(sum(csvs[0])/6,52.)
    for name,diagnostic in (('StormStudy',False),('StormReview',True)):
        dest=studio/name/'StormChecks'
        d=read(dest/'Checks.json')
        manifest=read(dest/'Manifest.json')
        assert manifest=={p.relative_to(dest).as_posix():sha(p)for p in dest.rglob('*')if p.is_file() and p.name!='Manifest.json'}
        assert d['expected']==d['completed']==168 and d['diagnostic_only'] is diagnostic and not d['failures']
        assert d['generated']==len(d['rows'])==24
        assert [q['code']for q in d['events']]==['record','reverse','front','back','flat','high','low']
        assert len(d['references'])==7 and len(d['inputs'])==(28 if diagnostic else 14)
        assert all(len(o['cells'])==7 and all(o['cells']) for o in d['rows'])
        assert sum(o['eligible']for o in d['rows'])==d['count']==(0 if diagnostic else 3)
        assert d['frontier']==([] if diagnostic else ['b7f8883f7ec29a6a'])
        assert all(row['eligible']==all(x['pass_goal'] for x in row['cells']) for row in d['rows'])
        assert len(d['options'])==(3 if diagnostic else 1)
        assert sha(chosen/'00-Reference.inp')==d['reference']
        for item in d['inputs']:
            f=dest/item['file']
            assert sha(f)==item['sha256']
            i=[e['code']for e in d['events']].index(item['event'])
            entry=d['references'][i] if not item['candidate'] else next(
                o['cells'][i]for o in d['options'] if o['id']==item['candidate'])
            assert entry['input_sha256']==item['sha256']
            text=f.read_text('utf8')
            event=d['events'][i]
            values=rain.parse_csv((f.parent/'Rain.csv').read_text('utf-8-sig'),profile)
            assert len(values)==len(event['values']) and all(math.isclose(x,y,abs_tol=1e-9) for x,y in zip(values,event['values']))
            original=next(q for q in d['inputs'] if q['event']=='record' and q['candidate']==item['candidate'])
            assert rain.apply((dest/original['file']).read_text('utf8'),event)==text
        with (dest/'Checks.csv').open(encoding='utf-8-sig',newline='') as inp:rows=list(csv.DictReader(inp))
        assert len(rows)==168 and sum(q['eligible_all']=='True'for q in rows)==7*d['count']
        if diagnostic:
            assert all(not q['eligible']for q in d['options']) and not (dest.parent/'Choices.json').exists()
            assert all('J8' in o['cells'][2]['nodes'] for o in d['options'])
        else:
            o=d['options'][0]
            assert o['eligible'] and abs(o['worst_peak_pct']-.188161)<1.e-6 and abs(o['worst_lower_pct']-.657174)<1.e-6
            assert [(r['id'],r['method'])for r in d['model_roles'][0]['plan']['rows']]==[('S3','deseal'),('S4','rg')]
            assert read(chosen/'Choices.json')['storms']['rows']==d['rows']
        if art:
            from verify_files import graphic
            print(name,graphic(dest,'Matrix'))
            if not diagnostic:print('insets',graphic(chosen,'Choices'))
    print('Verified two 168-pair records, 42 INPs, both CSV units, J8 warning and no adoption of diagnostic layouts.')
if __name__=='__main__':verify(Path(sys.argv[1]).resolve(),True)
