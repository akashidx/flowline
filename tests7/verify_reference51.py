from pathlib import Path
import os
from bridge7 import check,sha
BIN = {
    'Epaswmm5.exe': '49c2792d9797be446481524f30145c6cb8616a7eca6dc84004c32d3065cfb1f8',
    'swmm5.dll': 'a56a9c6d9889ea3df8f8e2ecae93901c63288ac1bc7033cd6dec05f026a08ed2',
    'epaswmm5.chm': '626f738561e8f4ba7f70506c4db4680be16f61673de4c5a5287210f25d31b42a',
    'tutorial.chm': 'dae95efd39457c6a07eb8ab96fda3b74ee4482c615b776dc8e5341436af47d79',
}
def check_app(root):
    for name,h in BIN.items():
        p=root/name
        check(p.is_file() and not p.is_symlink() and sha(p)==h,'经典版文件缺失或版本不符 / Wrong or missing classic file: '+name)
    check((Path(os.environ['WINDIR'])/'SysWOW64'/'vcomp100.dll').is_file(),'缺少 VC++ 2010 SP1 x86 OpenMP 运行组件 / Install the x86 OpenMP runtime')
    return root/'Epaswmm5.exe'

