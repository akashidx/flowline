"""Independent readback of the compact teaching project. Uses only the standard library."""
from pathlib import Path,PurePosixPath
import json,hashlib,math,csv,re,sys,struct
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def doc(p):return json.loads(p.read_bytes())
def verify(root):
    root=Path(root)
    pack=doc(root/'Exercise.json')
    assert pack['schema']=='Flowline.focus-exercise/1' and len(pack['retained'])==9
    def listing(folder,file):
        index=doc(folder/file)
        files=index['files']
        names=set(files)
        assert set(p.relative_to(folder).as_posix()for p in folder.rglob('*')if p.is_file())==names|{file}
        for f,h in files.items():
            assert not PurePosixPath(f).is_absolute() and '..' not in PurePosixPath(f).parts and chr(92) not in f
            assert not (folder/f).is_symlink() and sha(folder/f)==h
        return index
    listing(root,'Exercise.json')
    f=doc(root/'Focus.json')
    assert f['node']=='J8' and f['flow']=='LPS' and f['performed']==172 and f['skipped']==52
    assert f['summary']['paired_count']==pack['checked']==144
    assert sha(root/'Source.inp')==f['source_sha256']=='44268b9822ecee0f6e2732d6ec3f65522e892294677ca31cb0f5691a4af87542'
    assert pack['engine']==f['engine']=='217e16a3f8aab809ed188a7fe9e65361d3277540c5496fdaf1ce6caa36790530'
    for i,o in enumerate(f['options'],1):
        folder=root/'Layouts'
        name=f"{i:02d}-{o['id']}"
        assert sha(folder/(name+'.inp'))==doc(folder/(name+'.json'))['input_sha256']
    with (root/'Trials.csv').open(encoding='utf-8-sig',newline='') as fp:trials=list(csv.DictReader(fp))
    assert len(trials)==196 and sum(x['status']=='not_run'for x in trials)==52
    amounts={};seen=set()
    for model in pack['retained']:
        r,n=model['route'],model['number'];path=model['path']
        assert model['storm']==3 and model['report']==300 and path==f'Compare/{r:02d}s/{n:02d}'
        p=root/path
        assert model['input']==sha(p/'model.inp') and (r,n)not in seen
        seen.add((r,n))
        rpt=(p/'model.rpt').read_text('utf8')
        assert 'Build 5.1.010' in rpt[:160] and 'ERROR ' not in rpt
        flood=rpt.split('Node Flooding Summary')[1].split('Storage Volume Summary')[0].split('Outfall Loading Summary')[0]
        match=re.search(r'(?m)^\s*J8\s+\d+\.\d+\s+(\d+\.\d+)\s+\d+\s+\d+:\d+',flood)
        assert match
        peak=amounts[r,n]=float(match[1])
        for option in ([n] if n else [4,7]):
            row,=[x for x in trials if x['option']==str(option) and x['storm']=='3' and x['report_s']=='300' and x['routing_s']==str(r)]
            prefix='design' if n else 'base'
            assert row[prefix+'_sha256']==model['input'] and float(row[prefix+'_flood_peak'])==peak
        buf=(p/'model.out').read_bytes()
        # Binary file format 51000, solver build 5.1.010 per model.rpt.
        assert struct.unpack_from('<7i',buf)==(516114522,51000,4,12,12,11,0)
        assert struct.unpack_from('<iii',buf,len(buf)-12)==(47,0,516114522)
    assert seen=={(x,y)for x in (5,2,1)for y in (0,4,7)}
    assert [round(amounts[r,4]-amounts[r,7],2)for r in (5,2,1)]==[13.75,-9.96,11.33]
    a=root/'Original';b=root/'Revised'
    for folder,changed in [(a,False),(b,True)]:
        data=listing(folder,'FocusPlacement.json')
        assert data['revised'] is changed and data['selected']==f['default']=='583715a29fef7563'
        binding=doc(folder/'FocusBinding.json')
        assert [v['index'] for v in binding['selected']]==[4,7] and binding['node']=='J8'
        assert sha(folder/'FocusBinding.json')==doc(folder/'ChoiceSite.json')['choices_sha256']==sha(a/'FocusBinding.json')
        if (root.parent/'ChoiceBase/Link.json').is_file():assert sha(root.parent/'ChoiceBase/Link.json')==binding['link_sha256']
        for suffix in ('skp','blend'):assert (folder/('Choices.'+suffix)).stat().st_size>1000
    assert sha(root/'Focus.psd')==sha(a/'Focus.psd')!=sha(b/'Focus.psd')
    x=doc(b/'Details.json')
    assert x['focus']['trial']==4 and x['focus']['order']==1 and x['focus']['node']=='J8' and x['original_swmm_reused']
    plate,=x['plates'];d=plate['detail']
    assert d['id']=='S9' and d['units']==4 and abs(d['shift_m']-math.hypot(12,6))<1e-6
    assert all(abs(d[k]['area_m2']-480)<1e-6 for k in ('old','new'))
    assert [round(d[k]['clearance_m'],3) for k in ('old','new')]==[36.168,37.378]
    assert len(d['section']['old'])==len(d['section']['new'])==1
    assert len(list((root/'Edits').glob('Moved.*')))==2
    assert (b/'Detail-01.psd').read_bytes()[:4]==b'8BPS'
    print('Verified',len(pack['files']),'files, 144 pairs, 9 selected models and J8 relocation',flush=True)
if __name__=='__main__':verify(Path(sys.argv[1]))
