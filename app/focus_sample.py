"""Pinned Brookside teaching data. This path cannot read arbitrary studies or write to the project."""
from pathlib import Path
import json,hashlib,base64,os
import handoff,opt_spatial
from plan_session import guard
from focus_sample_id import SHA256

def dispatch(home,query):
    folder=Path(home).parent/'Studio'/'FocusStudy'
    action=query.get('action')
    if action=='available':return (folder/'Exercise.json').is_file()
    zh='节点练习资料缺失或已更改。请从同一版本的安装包恢复示例。'
    en='Missing or changed node exercise. Restore the examples from the same release.'
    def checked(key,expected):
        p=folder/key
        guard(p.is_file() and not any(handoff._linked(f.lstat()) for f in (folder.parent,folder,p.parent,p))
              and p.stat().st_size<=16*1024**2,zh,en)
        data=p.read_bytes()
        guard(hashlib.sha256(data).hexdigest()==expected,zh,en)
        return data
    try:
        index=json.loads(checked('Exercise.json',SHA256))['files']
        load=lambda key:checked(key,index[key])
        if action=='folder':
            os.startfile(str(folder))
            return True
        if action=='open':
            report=json.loads(load('Focus.json'))
            text=load('Source.inp').decode('utf8')
            rings,_,scale=opt_spatial._inp(text)
            return dict(lesson=report,text=text,map=dict(rings=rings,scale=scale,exclusions=[]))
        if action=='detail':
            guard(query.get('page')==0 and type(query.get('page')) is int,zh,en)
            plate,=json.loads(load('Revised/Details.json'))['plates']
            data=load('Revised/Detail-01.png')
            return dict(name='04 · S9  /  Detail-01.png',image='data:image/png;base64,'+base64.b64encode(data).decode('ascii'),
                        trace=dict(section=plate['detail']['section'],display=plate['display'],zone=plate['detail']['id']))
        if action=='copy':
            report=json.loads(load('Focus.json'))
            i=query.get('number')
            guard(type(i) is int and 1<=i<=len(report['options']) and
                  report['summary']['items'][i-1]['status'] in ('review','consistent'),
                  '请选择完整通过配对门槛的练习方案','Choose a fully screened example')
            opt=report['options'][i-1]
            path='Layouts/'+f"{i:02d}-{opt['id']}.inp"
            return dict(text=load(path).decode('utf8'),name=f'Brookside-Study-{i:02d}.inp',path='',generated=True)
    except (KeyError,OSError,TypeError,IndexError):guard(False,zh,en)
    guard(False,'未知练习操作','Unknown exercise action')
