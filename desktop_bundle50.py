"""Create the local Windows installer candidate. No system installation or publishing."""
from pathlib import Path
import hashlib, os, json, sys, argparse, zipfile, tempfile, subprocess, shutil
w=Path(__file__).resolve().parent
from stage_target import out,manifest
setup=w/'setup50'
def run(*args):
    subprocess.run([sys.executable,'-X','utf8','-B',*map(str,args)],cwd=w.parent,check=True)
def hashfile(f):
    with f.open('rb') as s:return hashlib.file_digest(s,'sha256').hexdigest()
def stage_payload(folder):
    # Exclude the legacy GUI, CHMs and redundant copy of the CLI. Desktop
    # functions only use the verified solver in _internal/engine.
    source=out/'Flowline-Windows.zip'
    idx=json.loads(manifest.read_text('utf8'))
    assert hashfile(source)==idx[source.name]
    payload=folder/'Flowline-Desktop.zip'
    drop=[]
    with zipfile.ZipFile(source) as base,zipfile.ZipFile(payload,'x',zipfile.ZIP_DEFLATED,compresslevel=3) as target:
        names=set(base.namelist())
        assert len(names)==len(base.namelist())
        assert {'Flowline/Flowline.exe','Flowline/Works.json','Flowline/Guide.pdf',
                'Flowline/_internal/engine/swmm5.exe','Flowline/_internal/ui/site_storm.js',
                'Flowline/docs/Yard-Check/Checks.json','Flowline/docs/Yard-Check/050-design.inp',
                'Flowline/docs/Yard-Check/100-design.out','Flowline/docs/Yard-Check/Readme.txt',
                'Studio/PhaseSite/Paint.skp','Studio/PhaseSite/Paint.blend','Studio/PhaseSite/Paint.json','Studio/PhaseSite/Manifest.json',
          'Studio/Phases/Phases.json','Studio/Phases/Selected.inp','Studio/Phases/Models/000.inp',
          'Studio/Phases/Flowline-Phases-ZH.pdf','Studio/Phases/Flowline-Phases-ZH.psd',
          'Studio/Siting/Steps.csv','Studio/Siting/S6-Moved.psd','Studio/Siting/Detail-01.pdf',
                'Flowline/docs/hub_number55_readsw76resultt76.png','Flowline/docs/hub_number55_readsw76matrixt76.png',
    'Flowline/docs/hub_number55_readhm76homet76.png','Flowline/docs/hub_number55_readwx76extendt76.png',
    'Flowline/docs/hub_number55_readti76outlett76.png','Flowline/docs/hub_number55_reader76layert76.png',
    'Flowline/docs/hub_number55_readphgoalt75.png','Flowline/docs/hub_number55_readcpbaset75.png',
          'Flowline/docs/hub_number55_readszpeakt75.png','Flowline/docs/hub_number55_readaxlayerst75.png',
          'Flowline/docs/hub_number55_readbkguardt74.png','Flowline/docs/hub_number55_readrpcheckt74.png',
         'Flowline/docs/hub_number55_readtxfilet74.png','Flowline/docs/hub_number55_readflattacht74.png',
         'Flowline/docs/hub_number55_readeditsourcet73.png','Flowline/docs/hub_number55_readmappatht73.png',
            'Flowline/docs/hub_number55_readhubpaintplant73.png','Flowline/docs/hub_number55_readhubhandoffpickt73.png',
            'Flowline/docs/guide_raincheck72.md','Flowline/docs/hub_number55_rainoverlay72.png','Flowline/_internal/ui/rain_samples.js',
            'Studio/Review/Review.pdf','Studio/Review/Review.psd','Studio/Review/Review.json','Studio/Review/Nodes.csv',
            'Studio/Review/Inputs/08-front-fine/A.inp','Studio/Review/Inputs/02-front/A.inp',
            'Flowline/docs/guide_folio71.md','Flowline/docs/hub_number55_foliooverview71.png',
            'Studio/Folio/Folio.pdf','Studio/Folio/Folio.psd','Studio/Folio/Folio.json','Studio/Folio/Folio.csv',
            'Studio/Folio/Edit/Move.psd','Studio/Folio/Edit/FolioXY.json','Studio/Folio/Edit/Choices.skp',
            'Studio/Folio/Edit/Choices.blend','Flowline/_internal/ui/folio_zh.svg','Flowline/_internal/ui/folio_en.svg',
            'Flowline/docs/guide_section70.md','Flowline/docs/hub_number55_sectionmatrix70.png',
    'Flowline/_internal/ui/section_ui.js','Flowline/_internal/ui/section_exercise.js',
    'Flowline/_internal/ui/section.css','Flowline/_internal/section_blend.py',
    'Studio/Section/Section.json','Studio/Section/Section.inp','Studio/Section/Section.blend',
    'Studio/Section/Section.skp','Studio/Section/Section.pdf','Studio/Section/Section.psd',
    'Flowline/docs/guide_relief69.md','Flowline/docs/hub_number55_reliefrim69.png',
    'Flowline/_internal/relief_blend.py','Flowline/_internal/ui/relief_ui.js',
    'Studio/Relief/Relief.skp','Studio/Relief/Relief.blend','Studio/Relief/Relief.psd',
    'Studio/Relief/Relief.dxf','Studio/Relief/Relief.pdf','Studio/Relief/GardenEdge.csv',
    'Studio/Inflow/Models/05-original.inp','Studio/Inflow/Trial.inp','Studio/Inflow/Intake.json',
                'Studio/Inflow/Intake.psd','Studio/Inflow/Trials.csv','Studio/Inflow/Intake.pdf',
                'Flowline/docs/guide_intake68.md','Flowline/docs/hub_number55_intakechecks68.png',
                'Flowline/_internal/ui/intake_ui.js','Flowline/_internal/ui/intake_view.js','Flowline/_internal/ui/intake.css',
   'Flowline/docs/guide_shift67.md','Flowline/docs/hub_number55_shiftadditional67.png',
   'Flowline/_internal/ui/shift_exercise.js','Flowline/_internal/ui/move_map.js','Flowline/_internal/ui/move_ui.js','Flowline/_internal/ui/move.css',
   'Flowline/docs/guide_yard66.md','Flowline/docs/hub_number55_yardsection66.png',
                'Flowline/_internal/yard_models.py','Flowline/_internal/ui/yard_art.js',
                'Flowline/_internal/ui/yard_ui.js','Flowline/_internal/ui/yard.css',
                'Flowline/docs/guide_learn65.md','Flowline/docs/hub_number55_learnfull65.png',
                'Flowline/_internal/ui/lessons.js','Flowline/_internal/ui/practice_art.js',
                'Flowline/_internal/ui/practices.js','Flowline/_internal/ui/tasks.js','Flowline/_internal/ui/labs.js',
                'Flowline/_internal/ui/learn.js','Flowline/_internal/ui/learn.css',
                'Flowline/_internal/ui/S1-synthetic.csv','Flowline/blender/FoldedVale/Reference.inp',
                'Flowline/blender/FoldedVale/FoldedVale.json','Flowline/blender/FoldedVale/Start.html',
                'Flowline/blender/FoldedVale/FoldedVale.skp','Flowline/blender/FoldedVale/FoldedVale.blend',
                'Studio/Paint/Paint.png','Studio/Paint/Paint.json',
                'Studio/Return/Shift/Shift.skp','Studio/Return/Cross/Cross.blend',
                'Studio/Placement/Cross/Flowline-Move-ZH.pdf','Studio/Placement/Shift/Flowline-Move-ZH.psd',
                'Studio/FocusStudy/Exercise.json','Studio/FocusStudy/Original/Choices.skp',
                'Studio/FocusStudy/Edits/Moved.blend','Studio/FocusStudy/Revised/Detail-01.psd',
                'Studio/ChoiceBase/Link.json','Studio/ChoiceModels/Choices.skp','Studio/ChoiceModels/Choices.blend',
                'Studio/StormCSV/example_mm.csv','Studio/StormCSV/example_mm_h.csv',
                'Studio/StormStudy/StormChecks/Matrix.psd','Studio/StormReview/StormChecks/Matrix.pdf',
                'Studio/StormStudy/StormChecks/Checks.csv','Flowline/docs/hub_number55_rainsetup.png',
                'Studio/StormSite/Plans/StormChecks/Overview.pdf','Studio/StormSite/Plans/StormChecks/Overview.psd',
                'Studio/StormSite/Plans/StormChecks/Overview.json','Flowline/docs/hub_number55_readsw77rankt77.png',
                'Flowline/docs/hub_number55_readsw77recoveryt77.png','Studio/StormSite/Choices.skp','Studio/StormSite/Choices.blend','Studio/StormSite/Plans/StormChecks/Matrix.psd',
    'Studio/StormSite/Plans/01-peak.inp','Studio/StormSite/Plans/02-least_area.inp','Studio/StormSite/Plans/Terrain/Ground.pdf',
    'Flowline/_internal/ui/guide76.js','Flowline/_internal/ui/site_weather.js','Flowline/_internal/ui/site_weather.css',
    'Studio/Combined/Plans/03-balanced.inp','Studio/Combined/Plans/Choices.psd',
                'Studio/Combined/Choices.blend','Studio/Combined/Choices.skp','Studio/Combined/Placement.json',
                'Studio/CombinedEdits/Moved.skp','Studio/CombinedEdits/Moved.blend','Studio/Convergence/study.csv',
                'Studio/CombinedReview/Detail-02.psd','Flowline/docs/hub_number55_mixresult.png',
                'Studio/ChoiceReview/Revised.psd','Rain2025/Fine/Lessons.json','Flowline/licenses/CHM_PRE-SOURCE.md',
                'Flowline/_internal/chm2025.sqlite3','Flowline/_internal/choice_blend.py','Studio/Alternatives/Choices.json','Studio/Alternatives/Footprints.dxf','Studio/Alternatives/Choices.psd',
                'Studio/Sections/Models.json','Studio/Sections/Section-A.skp','Studio/Sections/Section-B.skp',
                'Studio/Sections/Section-A.blend','Studio/Sections/Section-B.blend','Flowline/_internal/story_blend.py',
                'Studio/Study/Flowline-Study-ZH.psd','Studio/Study/Section.dxf','Studio/Study/Study.json'}<=names
        import archive_policy51
        shipping,system=archive_policy51.desktop_members(names)
        for member in base.infolist():
            name=member.filename
            if name in system:continue
            if name.lower().startswith('flowline/classic/') or name.lower()=='flowline/_internal/engine/vcomp100.dll':
                drop.append(name)
                continue
            if name.lower().endswith('.exe'):
                assert name in {'Flowline/Flowline.exe','Flowline/_internal/engine/swmm5.exe'},name
            f=Path(name);assert not f.is_absolute() and '..' not in f.parts
            assert not name.lower().endswith(('flowline.settings.json','.blend1','.tmp','.lnk'))
            assert hashfile(out/f)==idx[str(f)],name
            target.write(out/f,name)
    assert len(drop) in (0,8)
    import archive_policy51
    with zipfile.ZipFile(payload) as reviewed:
        archive_policy51.verify(reviewed.namelist())
        assert set(reviewed.namelist())==set(shipping)
        assert not any(map(archive_policy51.windows_supplied,reviewed.namelist()))
    (folder/'Windows-components.json').write_text(json.dumps(sorted(system),indent=2),'utf8')
    return payload
def build(version):
    job=Path(tempfile.mkdtemp(dir=setup,prefix='desktop-'))
    payload=stage_payload(job)
    from setup50 import build as setupbuilder
    result=setupbuilder.build(payload,version)
    assert result and result['package_sha256']==hashfile(payload)
    root=Path(result['output']).parent
    (job/'candidate.txt').write_text(str(root),'utf8')
    verify(root)
def verify(root):
    root=root.resolve(strict=True)
    assert root.parent==setup
    data=json.loads((root/'result.json').read_text('utf8'))
    p=setup/data['sandbox']
    assert p.resolve().parent==setup and p.name.startswith('verify-')
    assert hashfile(root/'Flowline-Setup-Windows.zip')==data['output_sha256']
    run(setup/'verify_decisions.py',root)
    run(w/'desktop50/audit_release.py',p)
    run(w/'verify.py',p/'Flowline','--without-tools')
    if (w/'release64/preflight.py').is_file():run(w/'release64/preflight.py',p/'Flowline')
    run(w/'test_works50.py',p)
    run(w/'paint_skp50/accept_release.py',p)
    run(w/'paint_blend50/accept_release.py',p)
    run(w/'test_extracted.py',p)
    run(w/'check_redraw51.py',p/'Studio')
    run(w/'story_checks52/verify_story_outputs.py','--studio',p/'Studio',p/'Studio/Study')
    run(w/'archive_policy51.py',out,root/'Files.tsv','--desktop')
    run(w/'return_skp51/frozen_test51.py',p)
    run(w/'frozen_models53.py',p)
    run(w/'replay54.py',p)
    run(w/'accept55.py',p)
    run(w/'qa57/audit57.py',p/'Studio/Combined/Plans','--engine',p/'Flowline/_internal/engine/swmm5.exe')
    run(w/'site57/verify_lesson.py',p/'Studio')
    run(w/'accept58.py',p/'Studio')
    run(w/'accept59.py',p/'Studio')
    run(w/'qanode60/check.py',p/'Studio/NodeStudy')
    run(w/'accept61.py',p/'Studio/FocusStudy')
    run(w/'check_detached61.py',p)
    if (w/'release64/check_relief.py').is_file():run(w/'release64/check_relief.py',p)
    if (w/'release64/check_section.py').is_file():run(w/'release64/check_section.py',p)
    run(w/'release64/check_folio.py',p)
    run(w/'release64/check_review.py',p)
    run(w/'verify.py',p/'Flowline','--verify-placement')
    assert not (p/'Flowline/Classic').exists()
    assert not list(p.rglob('vcomp100.dll'))
    assert hashfile(p/'Flowline/_internal/engine/swmm5.exe')==hashfile(w/'orig/swmm5.exe')
    assert hashfile(p/'Flowline/Guide.pdf')==hashfile(out/'Flowline/Guide.pdf')
    metadata=dict(output=data['output'],sandbox=str(p),sha256=data['output_sha256'],
                  counts=data['files'],installed_size=data['installed_bytes'],version=data['version'],
                  verified='Extract-only, preflight, desktop smoke, demos, library, SKP and BLEND, never installed')
    (root/'qualified.json').write_text(json.dumps(metadata,ensure_ascii=False,indent=2),'utf8')
    (w/'last-desktop.txt').write_text(str(root),'utf8')
    print('QUALIFIED',root,flush=True)
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--version',default='5.5')
    ap.add_argument('--verify',type=Path)
    opt=ap.parse_args()
    if opt.verify:verify(opt.verify)
    else:build(opt.version)
