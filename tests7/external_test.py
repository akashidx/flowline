"""No application is launched. Verify the registry, file handoff and macros."""
import sys, unittest, tempfile, types, os
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'app'))
from external7 import Registry,render
from main import atomic
class Tools(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        d=self.root=Path(self.temp.name)
        self.exe=d/'trusted app.exe'
        self.exe.write_bytes(b'inert dummy')
        self.app=types.SimpleNamespace(_pref=d/'settings.json',_ask=lambda *a:self.exe,_model=None,_out=None,_lang='zh',
                      _window=types.SimpleNamespace(create_confirmation_dialog=lambda *a:True,create_file_dialog=lambda *a:[str(d)]))
        self.db=Registry(self.app,d,d,atomic)
        self.row={'op':'save','title':'Example','program':str(self.exe),'args':'--file\n$INPFILE','directory':'','review':True,'wait':True}
    def save(self):
        self.db.call(dict(op='select'))
        return self.db.call(self.row)[-1]['key']
    def test_register(self):
        with self.assertRaises(ValueError):self.db.call(self.row)
        k=self.save();j=self.save()
        self.assertEqual(self.db.call(dict(op='up',key=j))[0]['key'],j)
        self.assertEqual(self.db.call(dict(op='delete',key=k))[0]['key'],j)
    def test_macro(self):
        self.assertEqual(render('--input=$INPFILE\nC:\\A B',{'$INPFILE':'项目 A.inp'}),['--input=项目 A.inp','C:\\A B'])
        with self.assertRaises(ValueError):render('$OUTFILE',{})
    def test_change(self):
        k=self.save();self.exe.write_bytes(b'changed')
        with self.assertRaises(ValueError):self.db.call(dict(op='run',key=k))
    def test_mock(self):
        k=self.save();text='[TITLE]\n;test\n[OPTIONS]\nFLOW_UNITS LPS\n'
        with patch('external7.subprocess.Popen') as fn:
            fn.return_value.poll.side_effect=[None,0]
            res=self.db.call(dict(op='run',key=k,text=text))
            self.assertEqual(fn.call_args.args[0],[str(self.exe),'--file',res['path']])
            self.assertEqual(False,fn.call_args.kwargs['shell'])
            self.assertTrue(Path(res['path']).is_file())
            poll=dict(op='poll',token=res['token'])
            self.assertTrue(res['waiting'] and self.db.call(poll)['waiting'])
            self.assertEqual(0,self.db.call(poll)['code'])
            fn.return_value.wait.assert_not_called()
    def test_detach_does_not_stop_app(self):
        k=self.save()
        with patch('external7.subprocess.Popen') as fn:
            fn.return_value.poll.return_value=None
            res=self.db.call(dict(op='run',key=k,text='[TITLE]\n;test\n[OPTIONS]\nFLOW_UNITS LPS\n'))
            result=self.db.call(dict(op='detach',token=res['token']))
            self.assertFalse(result['waiting'])
            fn.return_value.terminate.assert_not_called()
            self.assertTrue(Path(res['path']).exists())
if __name__=='__main__':unittest.main()
