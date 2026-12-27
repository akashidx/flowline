"""Black-box evidence reads once, then in-memory mutations. No file writes."""
from pathlib import Path
from copy import copy,deepcopy
import json
import struct
import sys
import unittest
from unittest.mock import patch
sys.dont_write_bytecode=True
import check_focus as cf

FOLDER=Path(__file__).resolve().parents[1]/'test/Flowline_NodeDesign_5a7e435c7f'

class Check(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original=cf.Archive(FOLDER)
        cls.cache={}
        cls.result=cf.verify(cls.original,lesson=True,cache=cls.cache)

    def setUp(self):
        self.a=copy(self.original)
        self.a.doc=deepcopy(self.original.doc)
        self.d=self.a.doc

    def fail_check(self,reason):
        with self.assertRaisesRegex(cf.Invalid,reason):
            cf.verify(self.a,lesson=True,cache=self.cache)

    def test_counts(self):
        r=self.result
        self.assertEqual((r['models'],r['pairs'],r['skipped'],r['reference_count']),(172,144,52,28))
        self.assertTrue(r['history_match'])
        self.assertEqual(r['csv_rows'],dict(Trials=196,Flags=25,Layouts=14,Footprints=112))
        self.assertEqual([i['status'] for i in r['layouts']],['failed']*3+['review','stopped','stopped','review'])

    def test_reject_bad_rpt(self):
        r=next(x for x in self.d['data'] if x['layout']==cf.SEARCH[0] and
               (x['event'],x['route'],x['step'])==(3,1,1))
        _,report,out=self.a.evidence(r['result']['cell']['input_sha256'])
        self.assertIn(b'26.64',report)
        info=cf.report(report.replace(b'26.64',b'21.05'),1,1,cf.PATTERNS['back'],['S9'])
        with self.assertRaisesRegex(cf.Invalid,'OUT flood vs RPT'):
            cf.binary(out,1,cf.PATTERNS['back'],info)

    def test_reject_shifted_out(self):
        _,rpt,out=self.a.evidence(cf.SOURCE)
        info=cf.report(rpt,5,300,cf.RAIN,[])
        data=bytearray(out)
        offset,=struct.unpack_from('<i',data,-16)
        struct.pack_into('<d',data,offset,cf.EPOCH+301/86400)
        with self.assertRaisesRegex(cf.Invalid,'tick'):
            cf.binary(data,300,cf.RAIN,info)

    def test_matrix_alias(self):
        self.d['data'][0]['event']=False
        self.fail_check('event')

    def test_wrong_land_cover(self):
        self.d['options'][0]['rows'][0]['after']+=.1
        self.fail_check('measure area')

    def test_rain(self):
        self.d['events'][0]['values'].reverse()
        self.fail_check('intensities')

    def test_wrong_cell(self):
        self.d['data'][0]['result']['cell']['peak_time']='2024-07-16T09:05:00'
        self.fail_check('peak_time')

    def test_wrong_flag(self):
        next(r for r in self.d['data'] if r['result']['flags'])['result']['flags'][0]['source']='OUT'
        self.fail_check('source')

    def test_duplicate_cell(self):
        self.d['data'][0]=self.d['data'][1]
        self.fail_check('event')

    def test_early_stop(self):
        self.d['data'].pop()
        self.fail_check('missing')

    def test_missing_is_not_zero(self):
        self.d['summary']['items'][4]['missing'].pop()
        self.fail_check('missing')

    def test_reverse(self):
        self.d['reversals'][0]['reversals'][2]['kind']='routing'
        self.fail_check('kind')

    def test_bad_selection(self):
        self.d.update(chosen_by_user=False,initial_default=cf.REFINED[0],default=cf.REFINED[1])
        self.fail_check('initial display')

    def test_user_selected_stopped(self):
        self.d.update(chosen_by_user=True,initial_default=cf.REFINED[0],default=cf.REFINED[1])
        self.assertTrue(cf.verify(self.a,cache=self.cache)['ok'])

    def test_no_duplicate_json_key(self):
        with self.assertRaisesRegex(cf.Invalid,'duplicate JSON'):
            cf.parse(b'{"node":"J8","node":"J8"}')

    def test_manifest_extra(self):
        read=cf.read
        def altered(p,*args):
            raw=read(p,*args)
            if p.name!='Manifest.json':return raw
            j=cf.parse(raw)
            j['files']['../outside.inp']=cf.SOURCE
            return json.dumps(j).encode()
        with patch.object(cf,'read',altered),self.assertRaisesRegex(cf.Invalid,'missing, extra'):
            cf.Archive(FOLDER)

    def test_blank_not_zero_csv(self):
        file=self.a.file
        def alter(name):
            raw=file(name)
            if name=='Trials.csv':
                raw=raw.replace(b'not_run,J8,L/s,,,',b'not_run,J8,L/s,,0,')
            return raw
        with patch.object(self.a,'file',alter):
            self.fail_check('Trials.csv row')

if __name__=='__main__':
    if len(sys.argv)>1 and not sys.argv[1].startswith('-'):
        FOLDER=Path(sys.argv.pop(1))
    unittest.main()
