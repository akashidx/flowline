"""Exercise the native file dispatcher locally, with an isolated picker and newly created files."""
import tempfile
import sys
from pathlib import Path

tests = Path(__file__).resolve().parent
sys.path.insert(0, str(tests.parent / 'app'))
import editor7

class Picker:
    path = None
    def _ask(self, *args):
        self.args = args
        return self.path

def reject(args):
    try:
        editor7.dispatch(picker, args)
    except ValueError:
        return
    raise AssertionError('Invalid input accepted')

picker = Picker()
testdir = Path(tempfile.mkdtemp(prefix='inp-files-', suffix='.local', dir=tests))
for operation in ('read','write','series'):
    assert editor7.dispatch(picker, {'op':operation,'text':'PUMP4\n0 1\n1 2\n'}) is None
for stem, text in [('曲线', 'PUMP4\r\n0\t1\r\n1\t2\r\n'),('系列', '10/1/2024\t09:00\t12.1\r\n09:10\t11.5\r\n')]:
    picker.path = testdir / (stem + ' 数据.dat')
    args = {'op':'write','series':stem=='系列','text':text}
    assert editor7.dispatch(picker, args) == str(picker.path)
    assert picker.args[-1] == ('TimeSeries.dat' if stem=='系列' else 'Curve.dat')
    reject({**args,'text':'different'})
    assert picker.path.read_bytes() == text.encode()
    assert editor7.dispatch(picker, {'op':'read'}) == text
    assert editor7.dispatch(picker, {'op':'series'}) == str(picker.path)
picker.path = testdir/'legacy.csv'
legacy = '; 旧曲线\r\n0,1\r\n1,2\r\n'
picker.path.write_bytes(legacy.encode('gb18030'))
assert editor7.dispatch(picker, {'op':'read'}) == legacy
reject({'op':'write','text':'not redirected'})
picker.path = testdir/'LID 透水.txt'
assert editor7.dispatch(picker, {'op':'lid-report'}) == picker.path.name
assert not picker.path.exists()
picker.path.write_bytes(b'existing')
reject({'op':'lid-report'})
assert picker.path.read_bytes()==b'existing'
picker.path = testdir/'invalid.txt'
picker.path.write_bytes(b'1,\x002')
reject({'op':'read'})
reject({'op':'write','text':'\0'})
reject({'op':'write','text':'3'*(editor7.LIMIT+1)})
reject({'op':'other'})
print('PASS local DAT and GB18030 file exchange, cancellation and no overwrite',testdir.name)
