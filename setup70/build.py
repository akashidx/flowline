"""Build a per-user Flowline 7.0 Windows kit without running compiled output.

The only process launched here is the .NET Framework compiler. No reflection,
setup, uninstaller, registration, shell shortcut or application launch is used.
"""
import argparse
import hashlib
import json
import mmap
import os
from pathlib import Path
import re
import shutil
import stat
import struct
import subprocess
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
CSC = Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
ICON = HERE.parent / 'app/Flowline.ico'
LICENSES = HERE.parent / 'licenses'
SOURCES = ['Setup.cs', 'Requirements.cs', 'Prerequisites.cs', 'Vc10Runtime.cs']
EXE = 'Flowline/Flowline.exe'
ENGINE = 'Flowline/_internal/engine/swmm5.exe'
OLD_EXE_SHA256 = 'cd45f24d107bdd9784e9cec2bd438a4930c57126aa84f4e61c4f08733c243191'
ENGINE_SHA256 = '217e16a3f8aab809ed188a7fe9e65361d3277540c5496fdaf1ce6caa36790530'
REQUIRED = (EXE, ENGINE, 'Flowline/licenses/Python.txt', 'Flowline/_internal/ui/index.html',
            'Flowline/_internal/ui/cartography7.js', 'Flowline/_internal/ui/print7.js')
BASENAME = 'Flowline-7.0'
MAX_FILE = 2**31 - 1
BLOCK = 1024 * 1024


def check(good, reason):
    if not good:
        raise ValueError(reason)


def stream_hash(f):
    return hashlib.file_digest(f, 'sha256').hexdigest()


def sha(path):
    with path.open('rb') as f:
        return stream_hash(f)


# All operations run inside Flowline. The legacy GUI is not included.



def safe(name):
    check(0 < len(name.encode('utf-16le')) // 2 <= 220 and
          not re.search(r'[<>:"\\|?*\x00-\x1f]', name), 'Invalid path: ' + name)
    for part in name.split('/'):
        check(part and part == part.strip() and not part.endswith('.') and
              not re.fullmatch(r'(?:CON|NUL|AUX|PRN|(?:COM|LPT)[0-9¹²³]|CONIN\$|CONOUT\$)',
                               part.split('.')[0].strip(), re.I), 'Reserved path: ' + name)
    base = name.rsplit('/', 1)[-1].lower()
    check(base not in ('epaswmm5.exe', 'vcomp100.dll', 'preferences.json', 'flowline7-ui.json', 'flowline.settings.json',
                       'desktop.ini', 'thumbs.db', 'pyvenv.cfg') and
          not base.endswith(('-setup.exe', '.lnk', '.pdb')) and
          name.split('/')[0].lower() not in ('classic', 'classic51') and
          not name.lower().startswith(('flowline/classic/', 'flowline/classic51/')) and
          '.git' not in name.lower().split('/'), 'Disallowed packaging input: ' + name)


def regular(path):
    info = path.lstat()
    check(not stat.S_ISLNK(info.st_mode) and not getattr(info, 'st_file_attributes', 0) & 0x400,
          'Reparse points are not allowed: ' + path.name)
    return info


def files(root):
    check(stat.S_ISDIR(regular(root).st_mode), 'Expected the frozen suite directory')
    found, seen = {}, set()
    def scan(folder):
        for item in sorted(folder.iterdir(), key=lambda p: p.name):
            name = item.relative_to(root).as_posix()
            safe(name)
            check(name.casefold() not in seen, 'Duplicate Windows path: ' + name)
            seen.add(name.casefold())
            info = regular(item)
            if stat.S_ISDIR(info.st_mode):
                scan(item)
            else:
                check(stat.S_ISREG(info.st_mode) and info.st_size <= MAX_FILE,
                      'Expected regular file below 2 GiB: ' + name)
                found[name] = (info.st_size, info.st_mtime_ns, info.st_ino)
    scan(root)
    check(EXE in found and sum(v[0] for v in found.values()) < 4 * 2**30,
          'Unexpected source size or missing ' + EXE)
    return found


def audit_notices(rows):
    """Match every local release notice, plus the component digest inventory."""
    actual = {name: (h, n) for h, n, name in rows}
    count = 0
    for notice in sorted(LICENSES.iterdir()):
        if not notice.is_file() or notice.name.startswith('.'):
            continue
        name = 'Flowline/licenses/' + notice.name
        check(actual.get(name) == (sha(notice), notice.stat().st_size) and notice.stat().st_size > 0,
              'Missing or changed license: ' + name)
        count += 1
    check(count >= 30, 'Incomplete 7.0 source notices')
    meta = json.loads((LICENSES / 'Runtime-Sources.json').read_text('utf-8-sig'))
    binary = {}
    for component in meta['components'].values():
        for name, entry in component['files'].items():
            binary['Flowline/_internal/' + name] = entry if isinstance(entry, str) else entry['sha256']
    refs = {'Flowline/licenses/' + k: v for k, v in meta['notices'].items()}
    check(len(binary) >= 7 and len(refs) >= 3, 'Incomplete runtime references')
    for name, digest in {**binary, **refs}.items():
        check(actual.get(name, (None,))[0] == digest, 'Runtime-Sources.json mismatch: ' + name)
    return dict(notices=count, runtime_notices=len(refs), runtime_binaries=len(binary))


def audit_source(root, listing):
    check(not HERE.is_relative_to(root) and not root.is_relative_to(HERE),
          'The frozen suite and installer workspace must be separate')
    check(sha(root / EXE) != OLD_EXE_SHA256, 'Legacy 6.3 executable. Freeze 7.0 first.')
    check(not any('classic51' in k.lower() or 'epaswmm5' in k.lower() or k.lower().endswith('.chm') for k in listing), 'Reference GUI is not a runtime component')
    for name in REQUIRED:
        check(name in listing, 'Missing 7.0 component: ' + name)
    check(sha(root / ENGINE) == ENGINE_SHA256, 'Unverified 5.1.010 engine')
    ui_dir=HERE.parent/'app'/'ui'
    for f in ui_dir.glob('*'):
        if f.suffix in ('.js','.css','.html'):
            deployed=root/'Flowline/_internal/ui'/f.name
            check(deployed.is_file() and sha(deployed)==sha(f),'Stale UI file: '+f.name)
    check((root/'Flowline/Guide7.pdf').is_file(), 'Missing 7.0 guide')
    index = (root / 'Flowline/_internal/ui/index.html').read_text('utf-8-sig')
    for ui in ('cartography7.js', 'print7.js'):
        check(ui in index, 'Missing UI entry: ' + ui)
    audit_notices([(sha(root / k), v[0], k) for k, v in listing.items()
                   if k.startswith('Flowline/licenses/') or k.lower().endswith('.dll')])


def package(root, listing, dest):
    rows = []
    with zipfile.ZipFile(dest, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for name, (n, _, _) in listing.items():
            item = zipfile.ZipInfo(name, date_time=(2020, 1, 1, 0, 0, 0))
            item.compress_type = zipfile.ZIP_DEFLATED
            item.create_system = 0
            item.external_attr = 0x20
            item.file_size = n
            h = hashlib.sha256()
            size = 0
            regular(root / name)
            with (root / name).open('rb') as f, z.open(item, 'w') as out:
                while chunk := f.read(BLOCK):
                    out.write(chunk)
                    h.update(chunk)
                    size += len(chunk)
            check(size == n, 'Input changed: ' + name)
            rows.append((h.hexdigest(), size, name))
    check(files(root) == listing, 'Input tree changed during packaging')
    check(dest.stat().st_size < 1_900_000_000, 'Payload too large for a single .NET PE resource')
    return rows


def check_zip(dest, rows):
    with zipfile.ZipFile(dest) as z:
        check(z.namelist() == [row[2] for row in rows], 'Archive file list mismatch')
        for i, (digest, size, name) in enumerate(rows):
            item = z.infolist()[i]
            check(item.file_size == size and item.orig_filename == name and
                  item.compress_type in (0, 8) and not item.flag_bits & 1, 'ZIP header: ' + name)
            with z.open(item) as stream:
                check(stream_hash(stream) == digest, 'ZIP data: ' + name)


def verify_pe(path, resources, constants):
    """Check the AMD64 managed GUI image and resource streams as inert bytes."""
    with path.open('rb') as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as pe:
        u16 = lambda pos: struct.unpack_from('<H', pe, pos)[0]
        u32 = lambda pos: struct.unpack_from('<I', pe, pos)[0]
        p = u32(60)
        opt = p + 24
        check(pe[:2] == b'MZ' and pe[p:p+4] == b'PE\0\0' and u16(p+4) == 0x8664 and
              u16(opt) == 0x20b and u16(opt+68) == 2, 'Not an AMD64 GUI image')
        def offset(rva):
            for j in range(u16(p+6)):
                row = opt + u16(p+20) + j * 40
                delta = rva - u32(row+12)
                if 0 <= delta < u32(row+16):
                    return u32(row+20) + delta
            raise ValueError('RVA outside PE sections')
        cli = offset(u32(opt+112+14*8))
        start = offset(u32(cli+24))
        end = start + u32(cli+28)
        check(start < end <= len(pe), 'Invalid .NET resource section')
        md = offset(u32(cli+8))
        md_end = md + u32(cli+12)
        check(pe[md:md+4] == b'BSJB' and md_end <= len(pe), 'Invalid .NET metadata')
        for constant in constants:
            check(pe.find(constant.encode('utf-16le'), md, md_end) >= 0, 'Expected build constant')
        # CSC embeds consecutive 8-byte aligned resource records, each prefixed
        # by its unpadded size. Only scan top-level records, never nested hits.
        records = []
        pos = start
        while pos + 4 <= end:
            size = u32(pos)
            if not size and end - pos < 8:
                break
            check(size and pos+4+size <= end, 'Truncated resource')
            with memoryview(pe)[pos+4:pos+4+size] as data:
                records.append((size, hashlib.sha256(data).hexdigest()))
            pos += (size + 4 + 7) & ~7
        check(len(records) == len(resources), 'Unexpected number of managed resources')
        for record, (name, obj) in zip(records, resources.items()):
            check(pe.find(b'Flowline.' + name.encode('ascii') + b'\x00', md, md_end) >= 0,
                  'Resource name: ' + name)
            check((obj.stat().st_size, sha(obj)) == record, 'Resource content: ' + name)


def compile_setup(job, payload, rows, test):
    index = job / 'Files.tsv'
    index.write_text(''.join(f'{h}\t{n}\t{name}\n' for h, n, name in rows), 'utf8', newline='\n')
    digest, index_hash = sha(payload), sha(index)
    n = sum(row[1] for row in rows)
    (job / 'Build.cs').write_text(
        'internal static class Build {\n'
        'internal const string Version="7.0", Version4="7.0.0.0", '
        f'Id="{digest[:16]}", Digest="{digest}", IndexHash="{index_hash}";\n'
        f'internal const int Count={len(rows)}; internal const long Size={n}L, ZipSize={payload.stat().st_size}L;\n'
        '}\n', 'ascii')
    env = {**os.environ, 'TEMP': str(job), 'TMP': str(job), 'TMPDIR': str(job)}
    def compile_one(output, remove, library=False):
        cmd = [str(CSC), '/nologo', '/platform:x64', '/optimize+', '/codepage:65001',
               '/target:library' if library else '/target:winexe', '/out:' + output,
               '/r:System.IO.Compression.dll', '/r:System.Drawing.dll', '/r:System.Windows.Forms.dll',
               '/r:Microsoft.CSharp.dll', '/resource:Files.tsv,Flowline.Index']
        if ICON.is_file() and not library:
            cmd.append('/win32icon:' + str(ICON))
        if test and not library:
            cmd.append('/define:STATIC_TEST')
        if remove:
            cmd.append('/define:REMOVE')
        else:
            cmd += ['/resource:Payload.zip,Flowline.Payload', '/resource:' + helper.name + ',Flowline.Remove',
                    'SetupHash.cs']
        cmd += [str(HERE / src) for src in SOURCES] + ['Build.cs']
        subprocess.run(cmd, cwd=job, env=env, check=True, timeout=480)
    helper = job / ('Removal.bin' if test else 'Remove-' + BASENAME + '.exe')
    if test:
        compile_one('RemovalBranch.dll', True, library=True)
    compile_one(helper.name, True)
    verify_pe(helper, {'Index': index}, [index_hash, digest])
    helper_hash = sha(helper)
    (job / 'SetupHash.cs').write_text(
        'internal static class Setup {internal const string HelperHash="' + helper_hash + '";}\n', 'ascii')
    setup = job / ('Setup.bin' if test else BASENAME + '-Setup.exe')
    if test:
        compile_one('SetupBranch.dll', False, library=True)
    compile_one(setup.name, False)
    verify_pe(setup, {'Index': index, 'Payload': payload, 'Remove': helper}, [index_hash, digest, helper_hash])
    out = job / ('StaticFixture.zip' if test else BASENAME + '-Windows.zip')
    with zipfile.ZipFile(out, 'x', compression=zipfile.ZIP_STORED) as z:
        z.write(setup, setup.name)
    setup_hash = sha(setup)
    check_zip(out, [(setup_hash, setup.stat().st_size, setup.name)])
    return dict(version='7.0', mode='compile-fixture' if test else 'production-static-check',
                files=len(rows), installed_bytes=n, zip_bytes=payload.stat().st_size, package_sha256=digest,
                setup_bytes=setup.stat().st_size, setup_sha256=setup_hash, output=out.name, output_sha256=sha(out),
                helper_sha256=helper_hash, index_sha256=index_hash, exe_sha256=next(h for h, _, k in rows if k == EXE),
                compiler_inputs={s: sha(HERE / s) for s in SOURCES + ['build.py']}, installer_run=False,
                uninstaller_run=False, zip_files_checked=len(rows), embedded_resources_checked=4)


def run(root):
    check(CSC.is_file(), 'No x64 .NET Framework compiler')
    test = root is None
    if not test:
        regular(root)
        root = root.resolve(strict=True)
        listing = files(root)
        audit_source(root, listing)
        check(shutil.disk_usage(HERE).free > sum(x[0] for x in listing.values()) * 3 + 64 * 1024**2,
              'Insufficient space for archive, setup and outer ZIP')
    job = Path(tempfile.mkdtemp(prefix='check-' if test else 'build-', dir=HERE))
    print('Workspace:', job.relative_to(HERE.parent), flush=True)
    if test:
        root = job / 'fixture'
        (root / 'Flowline').mkdir(parents=True)
        (root / EXE).write_bytes(b'STATIC DATA ONLY - not an executable\n')
        (root / '图纸 α.txt').write_text('程序包静态检查\n', encoding='utf8')
        (root / 'empty.txt').write_bytes(b'')
        listing = files(root)
    payload = job / 'Payload.zip'
    rows = package(root, listing, payload)
    if not test:
        check(next(h for h, _, k in rows if k == ENGINE) == ENGINE_SHA256, 'Solver changed')
        check(next(h for h, _, k in rows if k == EXE) != OLD_EXE_SHA256, 'Old application')
    check_zip(payload, rows)
    result = compile_setup(job, payload, rows, test)
    if not test:
        result.update(audit_notices(rows))
        check(files(root) == listing and all(sha(root / k) == h for h, _, k in rows),
              'Frozen kit changed during build')
    (job / 'result.json').write_text(json.dumps(result, indent=2), 'utf8')
    print('Static checks passed:', (job / result['output']).relative_to(HERE.parent), flush=True)
    print('SHA256:', result['output_sha256'], flush=True)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('suite', type=Path, nargs='?')
    ap.add_argument('--compile-test', action='store_true', help='Compile with a tiny inert fixture')
    args = ap.parse_args()
    if (args.suite is None) != args.compile_test:
        ap.error('Choose a frozen suite directory OR --compile-test')
    run(args.suite)
