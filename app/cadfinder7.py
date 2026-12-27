"""Read machine-wide Windows installer paths, including installations on non-system drives."""
from pathlib import Path
import os,re
from functools import lru_cache

@lru_cache(maxsize=1)
def registered():
    folders={'blender':[],'sketchup':[]}
    if os.name!='nt':return folders
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,r'SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall',0,winreg.KEY_READ|winreg.KEY_WOW64_64KEY) as key:
            for i in range(winreg.QueryInfoKey(key)[0]):
                try:
                    with winreg.OpenKey(key,winreg.EnumKey(key,i)) as sub:
                        name=winreg.QueryValueEx(sub,'DisplayName')[0]
                        if not isinstance(name,str):continue
                        if re.fullmatch(r'Blender(?: [\d.]+)?',name,re.I):kind='blender'
                        elif re.fullmatch(r'SketchUp(?: *Pro)? *20\d\d(?:\.\d+)?',name,re.I):kind='sketchup'
                        else:continue
                        folder=Path(winreg.QueryValueEx(sub,'InstallLocation')[0])
                        if not folder.is_absolute() or len(folder.drive)!=2:continue
                        file=folder/('blender.exe' if kind=='blender' else 'SketchUpAPI.dll')
                        if file.is_file() and not file.is_symlink():
                            if kind=='sketchup' and not (folder/'SketchUp.exe').is_file():continue
                            folders[kind].append((name,file))
                except (ValueError,TypeError,OSError):continue
    except OSError:pass
    return {k:[file for name,file in sorted(rows,reverse=True)] for k,rows in folders.items()}
