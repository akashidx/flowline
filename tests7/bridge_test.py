from pathlib import Path
import sys, tempfile, unittest, hashlib, types
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'app'))
import bridge7 as bridge, main
from projdeps import scan_dependencies
class TestRoundtrip(unittest.TestCase):
 def setUp(self):
    self.s=types.SimpleNamespace(_model=None)
    self.b=bridge.Bridge(self.s,main.HOME,main.EXAMPLES)
    self.text=(main.EXAMPLES/'Brookside.inp').read_text('utf8')
    self.wd=Path(tempfile.mkdtemp(dir=Path(__file__).parent,prefix='bridge-'))
 def test_runtime(self):
    self.assertFalse(hasattr(self.b,'root'))
    self.assertNotIn('Epaswmm5.exe',Path(bridge.__file__).read_text('utf8'))
 def test_copy(self):
    p=self.b.export(self.text,self.wd)
    self.assertTrue(self.b.review(self.text)['same'])
    file=Path(p['path'])
    file.write_bytes(self.text.replace('DYNWAVE','KINWAVE').encode('mbcs'))
    got=self.b.review(self.text)
    self.assertEqual(got['changes'][0]['id'],'OPTIONS')
    self.assertIn('KINWAVE',got['text'])
    self.assertRaises(ValueError,self.b.review,self.text+';more')
    self.s._model=self.wd/'Another.inp'
    self.assertRaises(ValueError,self.b.review,self.text)
 def test_reference(self):
    self.s._model=self.wd/'Project.inp'
    src=self.text+'\n[TIMESERIES]\nX FILE "地表 1.dat"\n[FILES]\nSAVE HOTSTART "x.hsf"\n'
    (self.wd/'地表 1.dat').write_bytes(b'example')
    p=Path(self.b.export(src,self.wd)['path'])
    staged=p.read_text('mbcs')
    self.assertNotIn('地表',staged)
    self.assertTrue((p.parent/'file0001.dat').is_file())
    self.assertFalse((self.wd/'x.hsf').exists())
    p.write_bytes(staged.replace('DYNWAVE','KINWAVE').encode('mbcs'))
    self.assertEqual(self.b.review(src)['text'],src.replace('DYNWAVE','KINWAVE'))
 def test_detect_dependency_changes(self):
    self.s._model=self.wd/'Project.inp'
    src=self.text+'\n[TIMESERIES]\nSeries FILE "rain.dat"\nOther FILE "rain.dat"\n[FILES]\nSAVE HOTSTART "end.hsf"\n'
    origin=self.wd/'rain.dat'
    origin.write_bytes(b'one')
    file=Path(self.b.export(src,self.wd)['path'])
    reads=self.b.current['reads']
    self.assertEqual(len(reads),1)
    linked=file.parent/next(iter(reads))
    self.assertEqual(linked.read_bytes(),b'one')
    self.assertFalse(self.b.status()['changed'])
    # An output produced by another program is not a staged input.
    (file.parent/'file0002.hsf').write_bytes(b'output fixture')
    self.assertTrue(self.b.review(src)['same'])
    linked.write_bytes(b'two')
    self.assertTrue(self.b.status()['changed'])
    self.assertRaisesRegex(ValueError,'Working.inp',self.b.review,src)
    file.write_bytes(file.read_bytes().replace(b'DYNWAVE',b'KINWAVE'))
    self.assertRaisesRegex(ValueError,'Working.inp',self.b.review,src)
    self.assertEqual(origin.read_bytes(),b'one')
    linked.write_bytes(b'one')
    self.assertEqual(self.b.review(src)['text'],src.replace('DYNWAVE','KINWAVE'))
    origin.write_bytes(b'new')
    self.assertRaisesRegex(ValueError,'Working.inp',self.b.review,src)
    origin.write_bytes(b'one')
    # A missing file must be refused without deleting any existing fixture.
    reads['missing.dat']=(origin,hashlib.sha256(b'one').hexdigest())
    self.assertRaisesRegex(ValueError,'Working.inp',self.b.review,src)
 def test_tempdir(self):
    option=' \tTempDir  "D:/project folder/temporary"  ; keep local'
    src=self.text.replace('[OPTIONS]','[OPTIONS] ; header\n'+option)
    src+='\n[TIMESERIES]\nTEMPDIR  08:00  4.0\n[JUNCTIONS]\nTEMPDIR 0 3\n'
    file=Path(self.b.export(src,self.wd)['path'])
    staged=file.read_text('mbcs')
    self.assertNotIn('project folder',staged)
    self.assertIn('TEMPDIR  08:00  4.0',staged)
    self.assertIn('TEMPDIR 0 3',staged)
    self.assertTrue(self.b.review(src)['same'])
    staged=staged.replace('DYNWAVE','KINWAVE').replace('[OPTIONS] ; header','[OPTIONS] ; header\nTEMPDIR "C:/foreign"')
    file.write_bytes(staged.encode('mbcs'))
    self.assertEqual(self.b.review(src)['text'],src.replace('DYNWAVE','KINWAVE'))
    file.write_bytes(staged.replace('[OPTIONS] ; header','[TITLE]').encode('mbcs'))
    self.assertRaisesRegex(ValueError,'OPTIONS',self.b.review,src)
    for fixture in ['[OPTIONS]\nTEMPDIR X','[OPTIONS]\n\nTEMPDIR X\n\n[A]\nID\n',
                   '[OPTIONS]\nTEMPDIR A\nFLOW_UNITS LPS\nTEMPDIR B\n[OPTIONS]\nTEMPDIR C\n']:
        reduced,kept=bridge._temp_options(fixture)
        self.assertEqual(bridge._temp_options(reduced,kept)[0],fixture)
 def test_hot_plan(self):
    src=self.text+'\n[FILES]\nSAVE HOTSTART "existing.hsf"\nSAVE OUTFLOWS "Flowline_7_final.hsf"\nUSE HOTSTART "q/Flowline_7_final_2.hsf"\n'
    changed=bridge.hot_source(src)
    self.assertEqual(bridge.hot_source(changed),changed)
    self.assertIn('SAVE HOTSTART "Flowline_7_final_3.hsf"',changed)
    self.assertIn('SAVE OUTFLOWS "Flowline_7_final.hsf"',changed)
    self.assertNotIn('existing.hsf',changed)
 def test_hot(self):
    a=bridge.hot_source(self.text)
    self.assertEqual(bridge.hot_source(a),a)
    f,w=bridge.hot_run(self.text,main.ENGINE,main.HASH,main.prepare,main.EXAMPLES,self.wd)
    print('Hot start saved',f.stat().st_size,w)
    self.assertEqual(f.read_bytes()[:15],b'SWMM5-HOTSTART4')
    initial=hashlib.sha256(f.read_bytes()).hexdigest()
    self.assertNotIn('ERROR ',(self.wd/'case.rpt').read_text('utf8'))
    d=self.wd/'next';d.mkdir()
    b=self.text+'\n[FILES]\nUSE HOTSTART "'+str(f)+'"\n'
    new,ws=bridge.hot_run(b,main.ENGINE,main.HASH,main.prepare,main.EXAMPLES,d)
    self.assertGreater(new.stat().st_size,39)
    self.assertEqual(new.read_bytes()[:15],b'SWMM5-HOTSTART4')
    self.assertIn('USE HOTSTART "aux',(d/'case.inp').read_text('utf8'))
    self.assertNotIn('ERROR ',(d/'case.rpt').read_text('utf8'))
    self.assertEqual(initial,hashlib.sha256(f.read_bytes()).hexdigest())
    def initial_storage(folder):
        table=(folder/'case.rpt').read_text('utf8').split('Flow Routing Continuity',1)[1]
        return float(next(line.split()[-1] for line in table.splitlines() if 'Initial Stored Volume' in line))
    # An actual restart must differ from the initially dry run. The solver
    # reconstructs its state, so final and initial printed volumes can differ.
    self.assertEqual(initial_storage(self.wd),0)
    self.assertGreater(initial_storage(d),0)
    print('Hot start loaded',new.stat().st_size,ws)
 def test_invalid(self):
    self.assertRaises(ValueError,self.b.export,self.text+'[FILES]\nUSE RAINFALL "missing9.rain"\n',self.wd)
if __name__=='__main__':unittest.main(verbosity=2)
