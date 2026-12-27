# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['app/main.py'],
    pathex=[],
    binaries=[],
    datas=[('app/section_blend.py','.'),('app/relief_blend.py','.'),('app/yard_models.py','.'),('app/design3_blender.py','.'),('app/paint_blend.py','.'),('app/story_blend.py','.'),('app/choice_blend.py','.'),('app/return_blend.py','.'),('app/climate','climate'),('app/ui', 'ui'), ('app/engine', 'engine'), ('app/blender/sample.json', 'blender'), ('app/blender/watershed.json', 'blender'), ('app/blender/swmm_bridge.py', 'blender')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
from pathlib import Path
if Path('app/rain25.sqlite3').is_file():
    a.datas.append(('rain25.sqlite3',str(Path('app/rain25.sqlite3').resolve()),'DATA'))
db=Path('app/chm2025.sqlite3').resolve(strict=True)
a.datas.append(('chm2025.sqlite3',str(db),'DATA'))
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='Flowline',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['app/Flowline.ico'],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='Flowline',
)
