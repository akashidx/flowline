"""Validate demo models including nested SKP metadata. Never re-save a user model."""
from pathlib import Path
import zipfile,sys,re,hashlib
def check(root):
    files=list(Path(root).rglob('*.skp'))
    assert files
    for file in files:
        with zipfile.ZipFile(file) as z:
            raw=z.read('meta/meta.dat')
            assert not re.search(rb'[A-Za-z]:[/\\]|\\\\[^\\]+\\|/Users/|/home/',raw),file
            assert not re.search(rb'(?:^|[\\/])\.\.[\\/]',raw),file
            for name in z.namelist():
                body=z.read(name)
                assert not any(ref in body.lower() for ref in (b'g:\\codex',b'c:\\users',b'g:/codex',b'c:/users')), (file,name)
    print('Nested SKP documents checked',len(files))
    return len(files)
if __name__=='__main__':check(sys.argv[1])
