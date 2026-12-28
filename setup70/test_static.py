"""Review the setup fixture as data only. Never launch generated files."""
import hashlib
from pathlib import Path
import sys
import unittest
import zipfile

import build as b

JOB = Path(sys.argv[1]) if len(sys.argv) > 1 else None


class Review(unittest.TestCase):
    def test_bad_paths(self):
        for bad in ('', 'a/../../x', '/absolute', 'a//b', 'a/../b', 'a/./b', 'drive:c', 'x\\file',
                    'COM¹.dat', 'lpt³.txt', 'AUX.any', 'CON ', 'CON .dat', 'x/e/', 'x/dir./f',
                    'x/end ', 'x:\n', 'x/😀' * 80, 'foo.lnk', 'flowline.settings.json', 'preferences.json',
                    'Flowline/Classic/Epaswmm5.exe', 'Classic51/example.exe', 'lib/VCOMP100.dll'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                b.safe(bad)
        for good in ('Flowline/Flowline.exe', '数据/区域 气象.txt', 'a-b/x_com1.txt'):
            b.safe(good)

    def test_isolation(self):
        source = (b.HERE/'Setup.cs').read_text('utf8')+(b.HERE/'InstallLocation.cs').read_text('utf8')
        for required in ('"Programs","Flowline-7.0"', 'Key=Uninstall+@"\\Flowline-7.0";',
                         'Name="Flowline 7.0"', 'LinkTitles={Name,Name,Name+" - Uninstall"}',
                         'if(!Files.NoEntry(path)) return null;', 'FileMode.CreateNew', 'Directory.Move(stage,root)',
                         'Files.Guard(current==null', 'Files.Guard(Files.NoEntry(root)', 'Files.Guard(reg.ValueCount==0',
                         'Application.ExecutablePath,Files.Helper', 'InstallLocation.VerifyIdentity(root,key)', 'InstallLocation.CheckSpace(root)', 'CreateStageName(root)', 'new FolderBrowserDialog()', 'AvailableFreeSpace', 'DriveType.Fixed', 'InstallLocation.Commit(root,stage,existing)',
                         'Files.Unchanged(path,ent)', 'Registry.CurrentUser.DeleteSubKey(Files.Key,false)',
                         'string Exe="Flowline/Flowline.exe"', 'Local\\Flowline70Setup_Desktop'):
            self.assertIn(required, source)
        for forbidden in ('Candidate', 'CANDIDATE', '验收版', '"Programs","Flowline"', '--verify-only', 'DeleteSubKeyTree',
                          'Registry.LocalMachine.', 'File.Replace(', 'FileMode.Create,', 'Directory.Delete(folder,true)'):
            self.assertNotIn(forbidden, source)
        main = (b.HERE.parent / 'app/main.py').read_text('utf8')
        self.assertIn("'Flowline-7.0'/'Settings'/'preferences.json'", main)
        self.assertNotIn("'Flowline'/'Settings'/'preferences.json'", main)

    def test_notices(self):
        import json
        rows = [(b.sha(p), p.stat().st_size, 'Flowline/licenses/' + p.name)
                for p in b.LICENSES.iterdir() if p.is_file()]
        refs = json.loads((b.LICENSES/'Runtime-Sources.json').read_text('utf-8-sig'))
        # Pure inventory fixture. Production hashes the actual DLLs in the kit.
        for component in refs['components'].values():
            for k, v in component['files'].items():
                rows.append((v if isinstance(v, str) else v['sha256'], 1, 'Flowline/_internal/' + k))
        self.assertGreaterEqual(b.audit_notices(rows)['runtime_binaries'], 7)
        for omit in ('GPL-3.0.txt', 'Python.txt', 'libcrypto-3.dll', 'Microsoft.Web.WebView2.Core.dll'):
            with self.subTest(omit=omit), self.assertRaises(ValueError):
                b.audit_notices([r for r in rows if not r[2].endswith('/' + omit)])

    def test_release_names_and_controls(self):
        self.assertEqual(b.BASENAME, 'Flowline-7.0.1')
        setup = (b.HERE/'Setup.cs').read_text('utf8')
        for name in ('安装 Flowline 7.0', '卸载 Flowline 7.0', '查看组件条款', '立即安装',
                     'Flowline 7.0 已就绪', '打开 Flowline', '确认卸载', '已完成卸载',
                     'Install Flowline 7.0', 'Uninstall Flowline 7.0', 'Open Flowline'):
            self.assertIn(name,setup)
        for name in ('Setup.cs','Prerequisites.cs','build.py'):
            s = (b.HERE/name).read_text('utf8').lower()
            for word in ('flowline-7-candidate', 'flowline-7.0-candidate', '7.0 candidate', '验收版'):
                self.assertNotIn(word,s)
        if JOB is not None:
            import json
            info = json.loads((JOB/'result.json').read_bytes())
            self.assertEqual(info['version'],'7.0.1')
            self.assertEqual(info['mode'],'compile-fixture')
            self.assertFalse(info['installer_run'] or info['uninstaller_run'])
            self.assertEqual(info['compiler_inputs'],{n:b.sha(b.HERE/n) for n in b.SOURCES+['build.py']})

    @unittest.skipUnless(JOB, 'Supply the check-* directory for PE and ZIP checks')
    def test_portable_zip(self):
        rows = []
        for line in (JOB/'Files.tsv').read_text('utf8').splitlines():
            digest, n, name = line.split('\t')
            b.safe(name)
            rows.append((digest, int(n), name))
        b.check_zip(JOB/'Payload.zip', rows)
        with zipfile.ZipFile(JOB/'Payload.zip') as z:
            for digest, n, name in rows:
                item = z.getinfo(name)
                if not name.isascii():
                    self.assertTrue(item.flag_bits & 0x800)
                self.assertEqual(hashlib.sha256(z.read(item)).hexdigest(), digest)
                for hypothetical in ('C:/A/Programs/Flowline-7.0/7.0-0123456789ab',
                                     'D:/资料/Programs/Flowline-7.0/7.0-f0e1d2c3b4a5'):
                    target = Path(hypothetical) / name
                    self.assertTrue(target.is_relative_to(Path(hypothetical)))
        fake_rows = [('0' * 64, n, k) for _, n, k in rows]
        with self.assertRaises(ValueError):
            b.check_zip(JOB/'Payload.zip', fake_rows)

    @unittest.skipUnless(JOB, 'Supply the check-* directory for PE and ZIP checks')
    def test_resources(self):
        resources = dict(Index=JOB/'Files.tsv', Payload=JOB/'Payload.zip', Remove=JOB/'Removal.bin')
        b.verify_pe(JOB/'Setup.bin', resources, [b.sha(x) for x in resources.values()])
        swapped = dict(resources, Remove=resources['Payload'], Payload=resources['Remove'])
        with self.assertRaises(ValueError):
            b.verify_pe(JOB/'Setup.bin', swapped, [])
        with self.assertRaises(ValueError):
            b.verify_pe(JOB/'Setup.bin', resources, ['0' * 64])


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]], verbosity=2)
