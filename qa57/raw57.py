"""Read the plain INP, RPT and little-endian OUT directly. Standard library only."""
from pathlib import Path
from collections import defaultdict
from datetime import datetime,timedelta
import struct,hashlib,json,math,os,re,subprocess,tempfile,stat

HERE=Path(__file__).resolve().parent
ENGINE=HERE.parent/'app/engine/swmm5.exe'
APPROVED='217e16a3f8aab809ed188a7fe9e65361d3277540c5496fdaf1ce6caa36790530'
FT=.3048
FLOW=('CFS','GPM','MGD','CMS','LPS','MLD')
CMS=dict(CFS=FT**3,GPM=.003785411784/60,MGD=3785.411784/86400,CMS=1.,LPS=.001,MLD=1/86.4)
SI=set(FLOW[3:])


class Reject(ValueError): pass

def require(q,msg):
    if not q:raise Reject(msg)


def number(v):
    require(type(v) is not bool and math.isfinite(float(v)),'non-finite value or boolean used as number')
    return float(v)


def close(a,b,label,tol=1e-6,rel=1e-9):
    require(math.isclose(number(a),number(b),abs_tol=tol,rel_tol=rel),f'{label} mismatch ({a} and {b})')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def load_json(data):
    def object_check(rows):
        obj=dict(rows)
        require(len(obj)==len(rows),'duplicate key in JSON')
        return obj
    return json.loads(data.decode('utf-8-sig'),object_pairs_hook=object_check,parse_constant=number,parse_float=number)


def read(p,mb=64):
    path=Path(p)
    s=path.lstat()
    require(stat.S_ISREG(s.st_mode) and not (getattr(s,'st_file_attributes',0)&0x400)
            and 0<s.st_size<=mb*1024**2,'invalid file or size')
    return path.read_bytes()


def write(path,data):
    path=Path(path)
    require(path.resolve().is_relative_to(HERE),'outside audit directory')
    with path.open('xb') as f:f.write(data)


def save(path,value):
    write(path,json.dumps(value,ensure_ascii=False,allow_nan=False,indent=2).encode('utf8'))


def fresh():
    folder=Path(tempfile.mkdtemp(prefix='audit-',dir=HERE))
    print('Evidence',folder,flush=True)
    return folder


def unique(rows,label):
    rows=list(rows);index={r[0]:r[1:] for r in rows}
    require(len(index)==len(rows)==len({k.casefold() for k in index}),f'duplicate {label}')
    return index


# This is a controlled sample replayer, not a generic INP runner. Never pass
# [FILES], external precipitation, CLI paths or optional LID report paths.
SAFE=set('TITLE OPTIONS EVAPORATION RAINGAGES TIMESERIES REPORT MAP JUNCTIONS COORDINATES '
         'OUTFALLS CONDUITS XSECTIONS SUBCATCHMENTS SUBAREAS INFILTRATION POLYGONS '
         'SYMBOLS LID_CONTROLS LID_USAGE VERTICES TAGS LOSSES TRANSECTS WEIRS ORIFICES '
         'PUMPS STORAGES STORAGE CURVES CONTROLS OUTLETS DIVIDERS'.split())
TOKEN=re.compile(r'"[^"]*"|[^\s";]+|;.*')


class Model:
    def __init__(self,data):
        self.data=data
        self.sha=sha(data)
        text=data.decode('utf8')
        require('\0' not in text and 0<len(data)<12*1024**2,'invalid INP')
        self.text=text
        sections=defaultdict(list);self.fields={}
        section='';offset=0
        for line in text.splitlines(keepends=True):
            stripped=line.lstrip('\ufeff').strip()
            tokens=[x for x in TOKEN.finditer(line) if not x[0].startswith(';')]
            if stripped.startswith('['):
                section=stripped.split(']',1)[0][1:].upper().strip()
                require(section in SAFE,'unapproved or external input section '+section)
            elif tokens:
                require(section in SAFE,'missing INP section')
                row=[x[0].strip('"') for x in tokens]
                if section!='TITLE':
                    require(not any(x.upper() in ('TEMPDIR','FILE','SAVE','USE') for x in row),
                            'external file or output not allowed')
                if section=='SUBCATCHMENTS':
                    require(len(row)>=8,'short catchment')
                    self.fields[row[0]]=(offset+tokens[4].start(),offset+tokens[4].end(),tokens[4][0])
                if section=='LID_USAGE':require(len(row)==8,'unsupported optional LID file or routing')
                if section=='RAINGAGES':require(len(row)==6 and row[4].upper()=='TIMESERIES','external rain')
                sections[section].append(row)
            offset+=len(line)
        self.s=sections
        self.opts={k.upper():v for k,v in unique(sections['OPTIONS'],'option').items()}
        self.flow=self.opts['FLOW_UNITS'][0].upper()
        require(self.flow in FLOW,'invalid FLOW_UNITS')
        self.si=self.flow in SI
        self.area_factor=10000. if self.si else 43560*FT**2
        self.length=1. if self.si else FT
        self.mm=1. if self.si else 25.4
        units=[v[1].upper() for v in sections['MAP'] if v[0].upper()=='UNITS']
        require(units in (['METERS'],['FEET']),'unsupported map units')
        self.map_scale=1. if units==['METERS'] else FT
        self.zones=unique(sections['SUBCATCHMENTS'],'catchment')
        require(0<len(self.zones)<=1000,'unexpected catchment count')
        self.area={k:number(q[2])*self.area_factor for k,q in self.zones.items()}
        self.percent={k:number(q[3]) for k,q in self.zones.items()}
        require(all(a>0 for a in self.area.values()) and all(0<=v<=100 for v in self.percent.values()),
                'invalid catchment data')
        self.lid=defaultdict(list)
        for row in sections['LID_USAGE']:
            sid,control,units,area,width,sat,frac,ret=row
            require(sid in self.zones and int(units)>0,'invalid LID deployment')
            self.lid[sid].append(dict(control=control,units=int(units),unit_area=number(area)*self.length**2,
                    width=number(width)*self.length,saturation=number(sat),feed=number(frac),ret=int(ret)))
        self.net={k:v-math.fsum(a['units']*a['unit_area'] for a in self.lid.get(k,())) for k,v in self.area.items()}
        require(min(self.net.values())>=-1e-5,'negative non-LID area')
        self.rings=defaultdict(list)
        names={k.casefold():k for k in self.zones}
        for sid,x,y in sections['POLYGONS']:
            self.rings[names[sid.casefold()]].append((number(x)*self.map_scale,number(y)*self.map_scale))
        for pts in self.rings.values():
            if len(pts)>1 and pts[0]==pts[-1]:pts.pop()
        require(set(self.rings)==set(self.zones),'missing or unknown boundary')
        require(sections['RAINGAGES'] and sections['TIMESERIES'],'missing rainfall input')
        self.weather=sha(repr([sections['RAINGAGES'],sections['TIMESERIES'],
              [(k,v[0]) for k,v in self.zones.items()]]).encode('utf8'))


def timeseries(binary,m):
    magic,version,unit,ns,nn,nl,np=struct.unpack_from('<7i',binary)
    start,props,offset,n,err,tail=struct.unpack_from('<6i',binary,-24)
    require(magic==tail==516114522 and version==51000 and err==0 and np==0 and
            0<=unit<6 and FLOW[unit]==m.flow and 0<ns<=1000 and 2<=n<=110000
            and 28<=start<props<offset<len(binary)-24,'invalid/unsupported OUT header')
    pos=start
    def integer():
        nonlocal pos
        val,=struct.unpack_from('<i',binary,pos);pos+=4
        return val
    labels=[]
    for size in (ns,nn,nl):
        group=[]
        for _ in range(size):
            count=integer();require(0<count<256,'OUT ID length')
            group.append(binary[pos:pos+count].decode('utf8'));pos+=count
        labels.append(group)
    require(pos==props and set(labels[0])==set(m.zones) and ns==len(m.zones),'all catchments must be saved')
    for j,size in enumerate((ns,nn,nl)):
        fields=integer()
        require(0<fields<=32,'bad OUT properties')
        pos+=4*fields
        if j==0:
            require(fields==1,'subcatchment area field missing')
            for k,sid in enumerate(labels[0]):
                area,=struct.unpack_from('<f',binary,pos+4*k)
                close(area*m.area_factor,m.area[sid],sid+' OUT area',1e-6,2e-7)
        pos+=4*size*fields
    columns=[]
    for required in (8,6,5,15):
        count=integer()
        require(count==required,'unexpected OUT variable count')
        code=[integer() for _ in range(count)]
        require(code==list(range(count)),'unexpected OUT column code')
        columns.append(count)
    zero,step=struct.unpack_from('<di',binary,pos)
    stride=8+4*(ns*columns[0]+nn*columns[1]+nl*columns[2]+columns[-1])
    require(step>0 and pos+12==offset and offset+n*stride==len(binary)-24,'unexpected OUT block layout')
    dates=[];sysq=[];rain=[];flood=[];outflow=[]
    sub={k:dict(q=[],rain=[]) for k in labels[0]}
    for i in range(n):
        p=offset+i*stride
        serial,=struct.unpack_from('<d',binary,p)
        t=datetime(1899,12,30)+timedelta(seconds=round(serial*86400))
        if dates:require((t-dates[-1]).total_seconds()==step,'skipped OUT sample')
        dates.append(t)
        system=struct.unpack_from('<15f',binary,p+stride-60)
        sysq.append(number(system[4]));rain.append(number(system[1]))
        flood.append(number(system[10]));outflow.append(number(system[11]))
        for j,k in enumerate(labels[0]):
            z=struct.unpack_from('<8f',binary,p+8+32*j)
            sub[k]['q'].append(number(z[4]));sub[k]['rain'].append(number(z[0]))
    return dict(unit=m.flow,dates=[t.isoformat() for t in dates],step=step,n=n,sub=sub,q=sysq,rain=rain,
                flood=flood,outflow=outflow,out_sha256=sha(binary))


def rpt(text,m):
    require('VERSION 5.1 (Build 5.1.010)' in text and not re.search(r'(?m)^[ \t]*ERROR\s+\d+',text),
            'engine build or RPT error')
    units=re.search(r'(?im)^\s*Flow Units\s*\.+\s*(\w+)',text)
    require(units and units[1]==m.flow,'RPT flow unit mismatch')
    hyd=text.split('Runoff Quantity Continuity',1)[1].split('Continuity Error',1)
    require(('hectare-m' if m.si else 'acre-feet') in hyd[0].splitlines()[0],'RPT volume unit')
    def values(block,key):
        line=re.search(r'(?m)^[ \t]*'+re.escape(key)+r'[ \t]*\.{2,}[ \t]+([^\r\n]+)',block)
        require(line,'missing RPT field '+key)
        return [number(v) for v in line[1].split()]
    def error(tail):
        x=re.search(r'^\s*\(%\)\s*\.+\s*(\S+)',tail)
        require(x,'RPT balance unavailable')
        return number(x[1])
    def table(name):
        if name not in text:return []
        lines=text.split(name,1)[1].splitlines()
        bars=[i for i,l in enumerate(lines[:16]) if re.fullmatch(r'\s*-{10,}\s*',l)]
        require(len(bars)>=2,'bad RPT table '+name)
        records=[]
        for line in lines[bars[1]+1:]:
            if not line.strip():break
            records.append(line.split())
        return records
    rain=values(hyd[0],'Total Precipitation')[1]*m.mm
    volume,depth=values(hyd[0],'Surface Runoff')
    vol_factor=10000 if m.si else 43560*FT**3
    continuity=error(hyd[1])
    require(abs(continuity)<=5,'runoff balance exceeds 5 percent')
    routing=None;loss=None
    if 'Flow Routing Continuity' in text:
        route=text.split('Flow Routing Continuity',1)[1].split('Continuity Error',1)
        routing=error(route[1]);require(abs(routing)<=5,'routing balance exceeds 5 percent')
        loss=values(route[0],'Flooding Loss')[1]*(1000. if m.si else 3785.411784)
    noncon=re.search(r'Percent Not Converging\s*:\s*(\S+)',text)
    sub=unique(table('Subcatchment Runoff Summary'),'RPT zone')
    require(set(sub)==set(m.zones),'RPT catchment table incomplete')
    lids={}
    for row in table('LID Performance Summary'):
        require(len(row)==10 and (row[0],row[1]) not in lids,'RPT LID data missing or repeated')
        lids[row[0],row[1]]=[number(v) for v in row[2:]]
    return dict(rain_mm=rain,volume_m3=volume*vol_factor,depth_mm=depth*m.mm,
                volume_quantum_m3=.001*vol_factor,continuity_pct=continuity,routing_pct=routing,
                flood_loss_m3=loss,nonconverging_pct=number(noncon[1]) if noncon else None,
                sub=sub,lids=lids)


def run(engine,wd,m):
    require(wd.resolve().is_relative_to(HERE) and not wd.exists(),'use a new isolated test folder')
    require(sha(read(engine,16))==APPROVED,'unverified engine')
    wd.mkdir()
    write(wd/'verify.inp',m.data)
    env=dict(os.environ,TEMP=str(wd),TMP=str(wd),TMPDIR=str(wd))
    p=subprocess.run([str(engine.resolve()),'verify.inp','verify.rpt','verify.out'],
          cwd=wd,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.STDOUT,
          timeout=50,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    require(p.returncode==0,'SWMM did not complete')
    a=rpt(read(wd/'verify.rpt').decode('utf8',errors='replace'),m)
    b=timeseries(read(wd/'verify.out',256),m)
    b['report']=a
    return b


def integral(q,step,unit):
    return (math.fsum(q)-(q[0]+q[-1])*.5)*step*CMS[unit]
