"""Editable 2D concept footprints in original map coordinates, converted to metres."""
import csv,math
from pair_export import cell
def write(root,proof):
    lines=[]
    def put(*args):lines.extend(str(a) for a in args)
    def shape(layer,ring):
        assert len(ring)>=3
        put(0,'LWPOLYLINE',100,'AcDbEntity',8,layer,100,'AcDbPolyline',90,len(ring),70,1)
        for x,y in ring:
            if not math.isfinite(x) or not math.isfinite(y):raise ValueError('Invalid coordinate')
            put(10,format(x,'.17g'),20,format(y,'.17g'))
    def layer(i,method):return f"FL_{i:02d}_{method.upper()}"
    labels=[('0',7),('FL_SITE',8),('FL_PROTECT',9),('FL_AVOID',1)]
    for i,op in enumerate(proof['options'],1):
        if op['score']['kind']=='mixed':
            labels.extend(((layer(i,'deseal'),30),(layer(i,'rg'),124)))
        else:labels.append((layer(i,op['score']['kind']),[94,154,30][i-1]))
    put(0,'SECTION',2,'HEADER',9,'$ACADVER',1,'AC1015',9,'$INSUNITS',70,6,9,'$MEASUREMENT',70,1,0,'ENDSEC',
        0,'SECTION',2,'TABLES',0,'TABLE',2,'LAYER',70,len(labels))
    for label,code in labels:
        put(0,'LAYER',100,'AcDbSymbolTableRecord',100,'AcDbLayerTableRecord',2,label,70,0,62,code,6,'CONTINUOUS')
    put(0,'ENDTAB',0,'ENDSEC',0,'SECTION',2,'ENTITIES')
    locked=set(proof['capacity']['protected'])
    for name,ring in proof['map']['rings'].items():shape('FL_PROTECT' if name in locked else 'FL_SITE',ring)
    for ring in proof['map']['exclusions']:shape('FL_AVOID',ring)
    with (root/'Footprints.csv').open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['option','type','layer','catchment','part','part_area_m2_repeated','vertex','x_m','y_m'])
        for i,op in enumerate(proof['options'],1):
            for z in op['layout']['rows']:
                tag=layer(i,z['kind'])
                for j,p in enumerate(z['parts'],1):
                    shape(tag,p['xy'])
                    for k,(x,y) in enumerate(p['xy'],1):
                        w.writerow([i,z['kind'],tag,cell(z['id']),j,p['area_m2'],k,x,y])
    put(0,'ENDSEC',0,'EOF')
    (root/'Footprints.dxf').write_bytes(('\r\n'.join(lines)+'\r\n').encode('ascii'))
