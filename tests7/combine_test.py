"""python -B -X utf8 tests7/combine_test.py [--engine]. No installation, GUI or source edits."""
from pathlib import Path
import hashlib, math, os, re, subprocess, sys, tempfile
HERE = Path(__file__).resolve().parent
APP = HERE.parent / 'app'
sys.path.insert(0, str(APP))
from combine7 import combine, dispatch, _Table

A = """SWMM5 Interface File
A
600 - seconds
2
FLOW LPS
TSS MG/L
2
南
West
Node Year Mon Day Hr Min Sec FLOW TSS
南 2024 02 29 23 55 00 2 40
West 2024 02 29 23 55 00 0 20
南 2024 03 01 00 05 00 6 80
West 2024 03 01 00 05 00 1 5
"""
B = """SWMM5

300
3
FLOW LPS
P UG/L
tss mg/l
2
WEST
East

west 2024 03 01 00 00 00 1.5 12 10
East 2024 03 01 00 00 00 2 50 30
WEST 2024 03 01 00 05 00 1 30 50
East 2024 03 01 00 05 00 4 60 40
WEST 2024 03 01 00 10 00 3 45 55
East 2024 03 01 00 10 00 4 50 55
"""

def fails(fn, word):
    try:
        fn()
    except ValueError as exc:
        assert word in str(exc), (word, str(exc))
    else:
        raise AssertionError('Expected error ' + word)


def check(wd):
    a, b, c = [wd / n for n in ['甲.dat', 'B.txt', '下游.dat']]
    a.write_text(A, 'utf-8-sig')
    b.write_text(B, 'utf8')
    desc, out = combine(a, b, '桥下 · 1')
    assert desc['nodes'] == 3 and desc['sample'] == ['南', 'West', 'East']
    assert desc['shared'] == ['West'] and desc['periods'] == 4 and desc['step'] == 300
    assert set(desc['warnings']) == {'linear', 'common', 'missing', 'outside'}
    assert b'\r\n' in out and out.startswith(b'SWMM5')
    c.write_bytes(out)
    tab = _Table(c)
    assert tab.title == '桥下 · 1'
    assert tab.params == [('FLOW', 'LPS'), ('TSS', 'MG/L'), ('P', 'UG/L')]
    assert list(tab.at(tab.times[0])) == [2,40,0, 0,0,0, 0,0,0]
    assert list(tab.at(tab.times[1])) == [4,60,0, 2,10.625,9, 2,30,50]
    assert list(tab.at(tab.times[2])) == [6,80,0, 2,27.5,15, 4,40,60]
    assert list(tab.at(tab.times[3])) == [0,0,0, 3,55,45, 4,55,50]
    fails(lambda:combine(a, a), 'different')
    fails(lambda:combine(a, b, 'hello\nSWMM5'), 'single line')
    bad = [
        ('[TITLE]\nOrdinary project', 'SWMM5'),
        (B.replace('LPS','CMS'), 'Units differ'),
        (B.replace('MG/L'.lower(),'#/L'), 'Units differ'),
        (B.replace('300\n','301\n'), 'off-step'),
        (B.replace('300\n','0\n'), 'Invalid step'),
        (B.replace('\n3\n','\n1\n'), 'Invalid step'),
        (B.replace('P UG/L','tss UG/L'), 'Duplicate ID'),
        (B.replace('P UG/L','P KG/L'), 'Invalid flow'),
        (B.replace('East\n\n','west\n\n'), 'Duplicate ID'),
        (B.replace('west 2024','east 2024'), 'node order'),
        (B.replace('2024 03 01','2023 02 29'), 'Invalid date'),
        (B.replace('00 00 00 2','00 05 00 2'), 'Different node times'),
        (B.replace('00 05 00','00 00 00'), 'Repeated'),
        (B.replace('00 05 00','00 03 00'), 'off-step'),
        (B.replace('1.5','NaN'), 'Invalid'),
        (B.replace('1.5','1e20000'), 'Invalid'),
        (B.replace('1.5 12','1.5 -12'), 'Negative'),
        (B.replace('1.5','-1.5'), 'Reverse flow'),
        (B[:B.rfind('East ')], 'Unexpected end'),
        (B[:B.index('WEST 2024')], 'two complete'),
        (B.replace('SWMM5', 'SWMM5\x00'), 'non-text'),
        (B.replace('00 00 00','00 00 01').replace('00 05 00','00 05 01').replace('00 10 00','00 10 01'), 'aligned'),
        (B.replace('2024','7124'), '2.5M'),
    ]
    x = wd/'invalid.dat'
    for raw, word in bad:
        x.write_text(raw, 'utf8')
        fails(lambda:combine(a, x), word)
    x.write_text(B[:B.index('WEST 2024')]+B[B.index('WEST 2024 03 01 00 10'):], 'utf8')
    assert _Table(x).gaps
    x.write_text(B, 'utf8')
    assert 'identical' in combine(b,x)[0]['warnings']
    for u in ('CFS', 'GPM', 'MGD', 'CMS', 'LPS', 'MLD'):
        text = 'SWMM5\n\n60\n1\nFLOW '+u+'\n1\nN\n\nN 2023 1 1 0 0 0 -1\nN 2023 1 1 0 1 0 -1.3\n'
        x.write_text(text, 'utf8')
        y = wd/'positive.dat'
        y.write_text(text.replace('-1','1'), 'utf8')
        info, merged = combine(x, y)
        assert 'signed' in info['warnings'] and merged.split()[-1] == b'0'

    class Host:
        _lang = 'en'
        paths = [a, b, None, c, wd/'saved.dat', wd/'stale.dat']
        def _ask(self, ext, label, name=''):
            assert bool(name) == (ext == 'dat')
            return self.paths.pop(0)
    host = Host()
    def call(op, **args):
        return dispatch(host,dict(op=op, ticket=ticket, **args))
    ticket = dispatch(host,dict(op='open'))
    refs = {k:call('pick',slot=k)['ref'] for k in 'AB'}
    assert call('check', **refs) == desc
    fails(lambda:call('save', **refs), 'confirm')
    fails(lambda:call('check', A='wrong',B=refs['B']), 'changed')
    args = dict(**refs, confirmed=True, title='桥下 · 1', path=str(wd/'ignored.dat'))
    assert call('save', **args) is None
    fails(lambda:call('save', **args), 'unused')
    assert call('save', **args)['size'] == len(out)
    assert (wd/'saved.dat').read_bytes()==out and not (wd/'ignored.dat').exists()
    assert a.read_text('utf-8-sig')==A and b.read_text('utf8')==B
    b.write_text(B.replace('1.5','1.6'), 'utf8')
    fails(lambda:call('save', **args), 'changed')
    assert not (wd/'stale.dat').exists()
    call('close')
    fails(lambda:call('check', **refs), 'changed')
    print('OK: validation, row alignment, mixed quality, interpolation, all six units, new-only save and stale checks')


def engine(wd):
    from results import Out
    exe = APP/'engine/swmm5.exe'
    assert hashlib.sha256(exe.read_bytes()).hexdigest() == '217e16a3f8aab809ed188a7fe9e65361d3277540c5496fdaf1ce6caa36790530'
    def run(tag, model):
        (wd/(tag+'.inp')).write_text(model, 'utf8')
        r = subprocess.run([str(exe),tag+'.inp',tag+'.rpt',tag+'.out'],cwd=wd,
            env=dict(os.environ,TEMP=str(wd),TMP=str(wd)),capture_output=True,timeout=25,
            creationflags=0x08000000 if os.name=='nt' else 0)
        report = (wd/(tag+'.rpt')).read_text('utf8')
        assert r.returncode == 0 and '5.1.010' in report
        assert not re.search(r'\bERROR\s+\d+',report), report[:900]
        return Out(wd/(tag+'.out'))

    upstream=(APP/'examples/WaterQuality.inp').read_text('utf8')
    run('west',upstream+'\n[FILES]\nSAVE OUTFLOWS west.dat\n')
    run('east',upstream.replace('Out1','Out2').replace('00:05:00','00:10:00').replace('EMC 75','EMC 50')+'\n[FILES]\nSAVE OUTFLOWS east.dat\n')
    info, merged = combine(wd/'west.dat',wd/'east.dat','两个上游')
    (wd/'both.dat').write_bytes(merged)
    assert info['step']==300 and info['periods']==48 and info['sample']==['Out1','Out2'], info
    result=run('downstream',"""[TITLE]
Test of two sources
[OPTIONS]
FLOW_UNITS LPS
FLOW_ROUTING DYNWAVE
START_DATE 07/16/2024
START_TIME 08:00:00
REPORT_START_DATE 07/16/2024
REPORT_START_TIME 08:00:00
END_DATE 07/16/2024
END_TIME 12:00:00
REPORT_STEP 00:05:00
ROUTING_STEP 00:00:05
THREADS 1
[FILES]
USE INFLOWS both.dat
[JUNCTIONS]
Out1 1 8
Out2 1 8
[OUTFALLS]
End1 0 FREE NO
End2 0 FREE NO
[CONDUITS]
C1 Out1 End1 100 0.013 0 0
C2 Out2 End2 100 0.013 0 0
[XSECTIONS]
C1 CIRCULAR 3 0 0 0 1
C2 CIRCULAR 3 0 0 0 1
[POLLUTANTS]
TSS MG/L 0 0 0 0
[REPORT]
NODES ALL
""")
    tab=_Table(wd/'both.dat')
    for i,node in enumerate(tab.nodes):
        q=result.series('node',node,3)
        c=result.series('node',node,6)
        wanted=max(tab.values[2*i::4])
        print(node, 'peak.dat', wanted,'LPS   saved lateral peak',round(max(q),4),'LPS   TSS',round(max(c),3),'mg/L')
        assert math.isclose(max(q),wanted,rel_tol=0.02)
        assert abs(max(c)-(75 if i==0 else 50))<1
    print('OK: 5.1.010 two SAVE OUTFLOWS runs -> combined.dat -> USE INFLOWS, with TSS and 5/10 min reports')


if __name__=='__main__':
    tmp = Path(tempfile.mkdtemp(dir=HERE,prefix='combine-test-',suffix='.local'))
    print(tmp.name)
    check(tmp)
    if '--engine' in sys.argv:
        engine(tmp)
