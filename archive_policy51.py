"""Filter legacy local-only files at the source of all archives, before compression."""
from pathlib import Path,PurePosixPath
import zipfile
def include(name):
    path=PurePosixPath(str(name).replace('\\','/').lower())
    assert not path.is_absolute() and '..' not in path.parts and path.parts
    return 'classic' not in path.parts and path.name!='vcomp100.dll'

def windows_supplied(name):
    """The Win10/11 target provides the Universal CRT and the API set.
    Never ship ambient DLLs picked up by PyInstaller through this host's PATH.
    CPython's VCRUNTIME140.dll is a different redistributable and retained.
    """
    path=PurePosixPath(str(name).replace('\\','/').casefold())
    return path.name=='ucrtbase.dll' or (path.name.startswith('api-ms-win-') and path.suffix=='.dll')

def desktop_members(names):
    members=[n for n in names if include(n)]
    system=[n for n in members if windows_supplied(n)]
    assert all(PurePosixPath(n).parent.as_posix().casefold()=='flowline/_internal' for n in system),system
    assert len(system) in (0,43),system
    if system:
        assert 'Flowline/_internal/ucrtbase.dll' in system
        assert len({n.casefold() for n in system})==43
    keep=[n for n in members if not windows_supplied(n)]
    verify(keep)
    assert {'Flowline/_internal/VCRUNTIME140.dll','Flowline/_internal/python311.dll'}<=set(keep)
    return keep,system

def verify(names):
    names=list(names)
    assert len(names)==len(set(n.casefold() for n in names))
    assert all(include(n) for n in names)
    exe=[n for n in names if n.lower().endswith('.exe')]
    assert set(exe) in ({'Flowline/Flowline.exe','Flowline/_internal/engine/swmm5.exe'},{'app/engine/swmm5.exe'}),exe
if __name__=='__main__':
    import json,sys
    root=Path(sys.argv[1]).resolve(strict=True)
    checks={}
    for kind,count in [('Source',1),('Windows',8)]:
        with zipfile.ZipFile(root/('Flowline-'+kind+'.zip')) as z:
            allowed=[n for n in z.namelist() if include(n)]
            skipped=[n for n in z.namelist() if not include(n)]
            verify(allowed)
            assert len(skipped) in (0,count)
            checks[kind]=dict(allowed=len(allowed),skipped=skipped)
            if kind=='Windows':
                if '--desktop' in sys.argv[3:]:
                    allowed,replaced=desktop_members(allowed)
                    checks[kind].update(allowed=len(allowed),windows_provided=len(replaced))
                index=Path(sys.argv[2]).read_text('utf8').splitlines()
                assert set(allowed)=={s.split('\t')[2] for s in index}
    for x in (r'a\VCOMP100.dll','Flowline/CLASSIC/file.txt','classic/demo.exe'):
        assert not include(x)
    print(json.dumps(checks,ensure_ascii=False))
