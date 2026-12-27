"""Read-only audit of the Combined lesson. Supply a Studio folder or --local.

The default checks records, file digests, graphics and independent geometry.
Only --native opens the two issued Moved copies through the existing local C
API and the Blender background worker. No editing or SWMM run is performed.
"""
from pathlib import Path
import argparse
import os
import copy
import csv
import json
import math
import sys
import tempfile

HERE=Path(__file__).resolve().parent
WORK=HERE.parent
sys.dont_write_bytecode=True
sys.path[:0]=[str(WORK/'app'),str(WORK/'testdeps'),str(WORK/'blend56')]
import choice_site as site
import choice_detail_geo as geo
import handoff
from pypdf import PdfReader
from verify_files import (graphic,measurement,parts,ring_error,fit,contains,close,
                          pairs,segment)

OFFSETS={'S3':[-6.5,3.125],'S6':[7.25,2.75]}
EXPECTED={'S3':('deseal',0,399.99996148,53.464382751,53.749762477,72.685222636),
          'S6':('rg',3,400.,65.051844009,58.492672851,108.337391046)}
ISSUED={'Choices.skp','Choices.blend','Terrain.csv','ChoiceSite.json'}
PAGES=['Revised','Detail-01','Detail-02']


def require(condition,why):
    if not condition:raise ValueError(why)


def read(path):
    return site._decode(handoff._file(path.parent,path.name).read_bytes())


def directories(studio):
    if studio is None:
        def local(key):
            return Path((WORK/f'last-{key}.txt').read_text('utf-8-sig').strip())
        return tuple(local(k) for k in ('base55','combo57','edits57','review57'))
    return tuple(studio/k for k in ('ChoiceBase','Combined','CombinedEdits','CombinedReview'))


def csvrows(path):
    with path.open('r',encoding='utf-8-sig',newline='') as stream:
        parser=csv.DictReader(stream,strict=True)
        require(parser.fieldnames and len(parser.fieldnames)==len(set(parser.fieldnames)),path.name)
        rows=list(parser)
    require(all(None not in r and None not in r.values() for r in rows),path.name)
    return rows


def inventory(folder,packet,opt,revised):
    bundle=site._Bundle(folder,'Placement.json')
    record=bundle.doc
    require(record['schema']=='Flowline.placement/1' and record['source']==packet['source'] and
            record['reference']==packet['source_sha256'] and record['id']==opt and
            site._equal(record['review'],packet.get('review')),'Placement reference or review mismatch')
    if revised:
        extra={'Details.json','Edit.json','Footprints.csv','Footprints.dxf','Sections.csv','Simulation.json'}
        extra.update(f'{stem}.{ext}' for stem in PAGES for ext in ('pdf','psd','svg','png'))
    else:
        extra={'Plans/Choices.json'}
    require(set(record['files'])==ISSUED|extra,'Incomplete placement inventory')
    require(site._equal(packet,read(folder/'ChoiceSite.json')),'Terrain replay does not match archive')
    return bundle


def terrain(folder,packet,zones,proof):
    # Recompute each footprint from original faces by clipping a ring against
    # the terrain. This is the opposite clipping order to the issuing module.
    items=parts(packet)
    rows=csvrows(folder/'Terrain.csv')
    table={(int(r['option']),r['id'],int(r['part'])):r for r in rows}
    require(len(rows)==len(table)==len(items) and items.keys()==table.keys(),'Terrain rows')
    for key,(o,r,p) in items.items():
        barriers=[*proof['map']['rings'].values(),*proof['map']['exclusions']]
        barriers.extend(q['xy'] for k,(_,_,q) in items.items() if k!=key and k[0]==key[0])
        measured=measurement(p,zones[r['id']],barriers)
        data=table[key]
        require(measured['clearance_m']>=packet['setback_m'] and data['purpose']==o['role']
                and data['model']==r['model'] and data['method']==r.get('method',o['kind'])
                and int(data['units'])==p['units'],'Terrain method or setback mismatch')
        for field,header in [('area_m2','area_plan_m2'),('min_z','min_z_m'),('max_z','max_z_m'),
                             ('slope_pct','mean_slope_pct'),('max_slope_pct','max_slope_pct'),
                             ('surface_m2','surface_m2'),('clearance_m','clearance_m')]:
            close(measured[field],float(data[header]))
    return len(items)


def xyz_ok(x,y,z,zone):
    for face in zone['faces']:
        tri=[zone['vertices'][i] for i in face]
        if contains(tri,[x,y]) and abs(fit(tri)[0]([x,y])-z)<1.e-7:return True
    return False


def section_check(page,item,zones,rows):
    key=item['id']
    cut=item['section']
    a,b=cut['a'],cut['b']
    length=math.dist(a,b)
    close(length,cut['length_m'])
    close(length,EXPECTED[key][-1])
    down=[(b[i]-a[i])/length for i in (0,1)]
    close(math.dist(down,item['new']['down']),0.)
    close(segment(item['new']['center'],a,b),0.)
    for label in ('old','new'):
        side=item[label]
        near=side['nearest']
        close(math.dist(near['a'],near['b']),side['clearance_m'])
        close(min(segment(near['a'],p,q) for p,q in pairs(side['xy'])),0.)
        close(segment(near['b'],*near['edge']),0.)
    for line in item['contours']:
        require(all(xyz_ok(x,y,line['z'],zones[line['id']]) for x,y in line['xy']),
                'Contour is off the source surface')
    lines=[r for r in rows if int(r['page'])==page]
    station=0.
    covered=[0.,0.]
    for i,r in enumerate(lines,1):
        require(r['zone']==key and int(r['part'])==item['index'] and int(r['segment'])==i,
                'Section sequence or zone mismatch')
        start,end=[float(r[f'station_{side}_m']) for side in ('start','end')]
        close(station,start)
        require(start<end<=length+1.e-7,'Section station bounds')
        station=end
        for tag,t in [('start',start),('end',end)]:
            x,y,z=[float(r[f'{v}_{tag}_m']) for v in 'xyz']
            close(x,a[0]+t*down[0])
            close(y,a[1]+t*down[1])
            require(xyz_ok(x,y,z,zones[r['ground_zone']]),'Section elevation mismatch')
        for j,(label,flag) in enumerate([('old','in_original'),('new','in_revision')]):
            inside=any(x<=(start+end)/2<=y for x,y in cut[label])
            require(int(r[flag])==int(inside),'Incorrect section occupancy')
            if inside:covered[j]+=end-start
    # These two teaching cuts have continuous terrain. Never apply this
    # particular expectation to new sites that legitimately have gaps.
    close(station,length)
    for j,label in enumerate(('old','new')):
        close(covered[j],sum(y-x for x,y in cut[label]))
    return len(lines)


def page_check(folder,stem,packet,item=None):
    info=graphic(folder,stem)
    reader=PdfReader(folder/(stem+'.pdf'),strict=True)
    page=reader.pages[0]
    text=page.extract_text()
    require('FLOWLINE' in text and packet['source'].upper() in text and
            len(page.get_contents().get_data())>1000 and len(text)>100 and
            '\ufffd' not in text and info['type_layers']>20,'PDF/PSD content unavailable')
    if item:
        method='去硬化' if item['kind']=='deseal' else '雨水花园'
        require(item['id'] in text and method in text and
                f"{item['new']['clearance_m']:.2f}" in text and
                f"{item['shift_m']:.2f}" in text,'Stale detail labels')
    return dict(text_layers=info['type_layers'],pdf_chars=len(text),
                max_psd_png_delta=info['max_psd_png_channel_delta'],pixels=info['pixels'])


def compare_move(before,after):
    a,b=parts(before),parts(after)
    require(a.keys()==b.keys(),'Revised part identities changed')
    errors=[]
    for k,(opt,row,p) in a.items():
        other,r,q=b[k]
        if opt['index']!=3:
            require(site._equal(opt,other),'Unselected option changed')
            continue
        key=row['id']
        method,count,area,first,last,_=EXPECTED[key]
        require(row['method']==r['method']==method and count==row['units']==r['units']
                and p['units']==q['units']==count,'Incorrect method or unit count')
        close(p['area_m2'],area)
        close(q['area_m2'],area)
        close(first,p['clearance_m'])
        close(last,q['clearance_m'])
        dx,dy=OFFSETS[key]
        error=ring_error([[x+dx,y+dy] for x,y in p['xy']],q['xy'])
        close(error,0.)
        errors.append(error)
    require(len(errors)==2,'Expected both mixed footprints')
    return max(errors)


def check_edits(native,design,original,edits,before,after,issued):
    moves=read(edits/'Moves.json')
    require(moves['schema']=='Flowline.test-moves/1' and moves['placement_sha256']==issued.digest
            and moves['source']==before['source'] and moves['index']==3 and moves['id']==issued.doc['id']
            and moves['offset_m']==OFFSETS and set(moves['files'])=={'Moved.skp','Moved.blend'},
            'Unrelated edit lesson')
    records={}
    for ext in ('blend','skp'):
        path=handoff._file(edits,'Moved.'+ext)
        record=moves['files'][path.name]
        src='Choices.'+ext
        require(record['source']==src and record['source_sha256']==issued.files[src] and
                record['sha256']==handoff._hash(path) and record['sha256']!=issued.files[src],
                'Moved file digest or source mismatch')
        summary=record['review']
        require(summary['id']==moves['id'] and summary['changed']==summary['parts']==2 and
                0<=record['max_coordinate_error_m']<1.e-7,'Edit metadata mismatch')
        close(summary['area_delta_m2'],0.)
        close(summary['max_vertex_shift_m'],max(math.hypot(*d) for d in OFFSETS.values()))
        records[ext]=dict(digest_verified=True,native_extract=False)
    if native:
        import choice_skp,choice_blend
        original_temp=tempfile.tempdir
        tempfile.tempdir=str(HERE)
        try:
            for ext,app,program,base in (
                ('blend',choice_blend,Path(os.environ['BLENDER_EXE']),'Landscape.blend'),
                ('skp',choice_skp,Path(os.environ['SKETCHUP_API']),'Analysis.skp')):
                path=edits/('Moved.'+ext)
                model=app.extract(program,design/base,original/'ChoiceSite.json',path,moves['id'])
                output=site.review(original/'Plans',design,model)
                err=compare_move(before,output)
                expected=moves['files'][path.name]
                require(site._equal(output['review'],expected['review']),'Native measurements differ')
                close(err,expected['max_coordinate_error_m'],1.e-9)
                if ext=='blend':
                    require(site._equal(output,after),'Revised package is not the Blender edit')
                records[ext].update(native_extract=True,max_coordinate_error_m=err,
                                    area_delta_m2=output['review']['area_delta_m2'])
        finally:
            tempfile.tempdir=original_temp
    return records


def verify(studio=None,native=False):
    require(__debug__,'Run without -O so the independent image and measurement checks remain enabled')
    design,original,edits,review=directories(studio)
    plans=original/'Plans'
    proof=read(plans/'Choices.json')
    before=site.bind(plans,design)
    after=site.review(plans,design,read(review/'Edit.json'))
    option=before['options'][2]
    key=option['id']
    require(option['index']==3 and option['kind']=='mixed' and option['role']=='balanced' and
            key==after['review']['id']=='7521da5f3820260d' and after['review']['changed']==2,
            'Unexpected lesson candidate')
    issued=inventory(original,before,key,False)
    edited=inventory(review,after,key,True)
    zones={z['name']:z for z in read(design/'ModelSite.json')['zones']}
    measured=[terrain(folder,p,zones,proof) for folder,p in ((original,before),(review,after))]
    require(measured==[5,5],'Terrain table size')
    compare_move(before,after)
    expected=copy.deepcopy(proof)
    final=parts(after)
    # The application exports area measured from the projected TIN fragments.
    for i,o in enumerate(expected['options'],1):
        for r in o['layout']['rows']:
            for j,p in enumerate(r['parts'],1):
                p['xy']=final[i,r['id'],j][2]['xy']
                p['area_m2']=final[i,r['id'],j][2]['area_m2']
    cad=site._FootprintCheck()
    site.choice_plan.write(cad,expected)
    require(all(edited.files[k]==v for k,v in cad.result.items()),'Edited CAD/CSV footprints mismatch')
    sim=read(review/'Simulation.json')
    require(sim['schema']=='Flowline.placement-results/1' and sim['source']==before['source_sha256'] and
            site._equal(sim['baseline'],proof['hydraulic']) and
            site._equal(sim['options'],[dict(id=e['score']['id'],role=e['role'],
                       hydraulic=e['hydraulic'],scores=e['score']) for e in proof['options']]),
            'Review did not preserve original simulation records')
    data=read(review/'Details.json')
    require(data['schema']=='Flowline.terrain-change/1' and data['option']==key and
            data['units']=='m' and data['original_swmm_reused'] is True and
            all(data[k]==after[k+'_sha256'] for k in ('source','link','choices')),'Detail provenance')
    details=geo.build(plans,design,before,after,key)
    require([p['name'] for p in data['plates']]==PAGES[1:] and
            site._equal(details,[q['detail'] for q in data['plates']]),'Detail replay mismatch')
    sections=csvrows(review/'Sections.csv')
    drawings={'Choices':page_check(plans,'Choices',before),'Revised':page_check(review,'Revised',after)}
    summary=[]
    for i,item in enumerate(details,1):
        zone=item['id']
        method,units,area,gap0,gap1,length=EXPECTED[zone]
        require(item['kind']==method and item['units']==units,'Section method mismatch')
        close(item['dx'],OFFSETS[zone][0])
        close(item['dy'],OFFSETS[zone][1])
        close(item['shift_m'],math.hypot(*OFFSETS[zone]))
        close(item['old']['clearance_m'],gap0)
        close(item['new']['clearance_m'],gap1)
        n=section_check(i,item,zones,sections)
        stem=PAGES[i]
        drawings[stem]=page_check(review,stem,after,item)
        summary.append(dict(zone=zone,method=method,units=units,xy_shift_m=[item['dx'],item['dy']],
                            clearance_m=[item['old']['clearance_m'],item['new']['clearance_m']],
                            section_m=item['section']['length_m'],csv_segments=n))
    require(len(summary)==2 and len(sections)==sum(s['csv_segments'] for s in summary),'Section table length')
    models=check_edits(native,design,original,edits,before,after,issued)
    issued.confirm()
    edited.confirm()
    return dict(verified=True,option=key,models=models,terrain_rows=measured,details=summary,drawings=drawings,
                native_mode='offline Blender background + SketchUp C API' if native else
                            'manifest and digest checks only; native files were not parsed',
                swmm_rerun=False)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('studio',type=Path,nargs='?',help='Extracted Studio directory')
    parser.add_argument('--local',action='store_true',help='Use the four current work pointers')
    parser.add_argument('--native',action='store_true',help='Read the two supplied lesson copies via local native bridges')
    args=parser.parse_args()
    if args.local==(args.studio is not None):parser.error('Use either a Studio path or --local')
    print(json.dumps(verify(args.studio,args.native),ensure_ascii=False,allow_nan=False,indent=2))
