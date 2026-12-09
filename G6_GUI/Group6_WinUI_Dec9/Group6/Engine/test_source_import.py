import unittest, pathlib, json, tempfile, zipfile
from source_import import import_source,WELLS,matrix,raw_matrix
from exporter import defaults,configure,generate,experiment_config
from planner import plan
from engine import dispatch
from test_planner import fixture
EXAMPLES=pathlib.Path(__file__).resolve().parents[2]/'Examples'

class SourceImportTests(unittest.TestCase):
    def test_single_sheet_and_ties(self):
        data=import_source(EXAMPLES/'Mock_Source_Plate.xlsx');p=data['plates'][0]
        self.assertEqual(len(data['plates']),1);self.assertEqual(len(p['ranked']),96);self.assertEqual(set(p['od600'].values()),{1});self.assertEqual(p['ranked'][:9],WELLS[:9]);self.assertNotIn('generation',data)
    def test_two_sheets(self):
        for f in ('Mock_Two_Plates.xlsx','Mock_Two_Plates_Alternative.xlsx'):
            data=import_source(EXAMPLES/f);self.assertEqual([p['name'] for p in data['plates']],['Plate 1','Plate 2'])
            for p in data['plates']:
                self.assertEqual([p['od600'][w] for w in p['ranked']],sorted([p['od600'][w] for w in p['ranked']],reverse=True));self.assertIn('No verified layout',p['layout_note'])
    def test_control_exclusion(self):
        layout={w:('P1' if w in WELLS[:8] else 'Negative' if w in WELLS[8:10] else 'Unused') for w in WELLS}
        p=import_source(EXAMPLES/'Mock_Source_Plate.xlsx',layout)['plates'][0]
        self.assertEqual(p['ranked'],WELLS[:8]);self.assertIn('Current plan layout',p['layout_note'])
    def test_bad_layout(self):
        with self.assertRaises(ValueError):import_source(EXAMPLES/'Mock_Source_Plate.xlsx',{'A1':'P1'})
    def test_no_history(self):
        g=fixture();g['generation_history']=[{'generation':3}];g['source_generation']=3;g['source_plate']='Source.xlsx · End point';g['source_mode']='imported'
        r=dispatch({'action':'preview','config':g});self.assertNotIn('generation_history',r['config']);self.assertNotIn('source_generation',r['config']);self.assertEqual(r['config']['source_plate'],g['source_plate']);saved=dispatch({'action':'configuration','config':g})['experiment_config'];self.assertEqual(saved,experiment_config(r['config']));self.assertNotIn('source_generation',saved);self.assertNotIn('generation_history',saved)
    def test_import_dispatch(self):
        result=dispatch({'action':'import_source','path':str(EXAMPLES/'Mock_Source_Plate.xlsx')});self.assertEqual(len(result['source']['plates']),1)
        with self.assertRaises(ValueError):dispatch({'action':'import_generation'})
    def test_parent_selection_roundtrip(self):
        p=import_source(EXAMPLES/'Mock_Source_Plate.xlsx')['plates'][0];g=fixture();g['source_volume_ul']=150;g['parent_layout']=[{'parent':i+1,'source_well':w,'od600':p['od600'][w],'columns':[i+1]} for i,w in enumerate(p['ranked'][:3])];saved=experiment_config(g);self.assertEqual(configure(saved)['parent_layout'],g['parent_layout']);self.assertEqual(saved['source_volume_ul'],150)
    def test_nine_parents_capacity(self):
        g=defaults();g['parent_layout']=[{'parent':i+1,'source_well':WELLS[i],'od600':4,'columns':[i+1]} for i in range(9)];r=plan(configure(g));self.assertEqual(r['occupied'],92);self.assertEqual(r['control_columns'],3);self.assertEqual(r['normalization'][-1]['normalization_well'],'A9:H9');self.assertEqual(r['multi_tip_sets'],12)
    def test_wrong_wavelength(self):
        with self.assertRaises(ValueError):raw_matrix({'A1':'Raw Data (485/520)'})
    def test_bad_matrix(self):
        with self.assertRaises(ValueError):matrix({'A1':1})
    def test_default_od1_not_feasible(self):
        r=plan(defaults());self.assertAlmostEqual(r['normalization'][0]['parent_ul'],120);self.assertTrue(any('available' in e for e in r['errors']))
