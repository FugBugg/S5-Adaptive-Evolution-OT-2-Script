import ast, json, unittest
from exporter import configure, experiment_config, BASE, GUI_SETTINGS
from engine import dispatch
from planner import plan
from test_planner import fixture

class ExperimentExportTests(unittest.TestCase):
    def test_shared_volume(self):
        g=fixture();g['source_volume_ul']=75
        r=plan(configure(g))
        self.assertTrue(all(p['recoverable_ul']==75 for p in r['normalization']))
        self.assertTrue(all('source_volume_ul' not in p for p in configure(g)['parent_layout']))
    def test_shared_volume_block(self):
        g=fixture();g['source_volume_ul']=25
        self.assertTrue(any('available' in e for e in plan(configure(g))['stage_errors'][0]))
    def test_legacy_volume(self):
        g=fixture();g.pop('source_volume_ul');g['parent_layout'][0]['source_volume_ul']=90;g['parent_layout'][1]['source_volume_ul']=80
        self.assertEqual(configure(g)['source_volume_ul'],80)
    def test_only_configuration(self):
        g=fixture();g['generation_history']=[{'generation':3,'measurements':[1,2,3]}];g['unexpected_report']={'x':1}
        saved=experiment_config(g)
        self.assertEqual(set(saved),set(BASE)|set(GUI_SETTINGS))
        self.assertNotIn('generation_history',saved);self.assertNotIn('unexpected_report',saved)
    def test_export_roundtrip_with_hardware(self):
        g=fixture();g['source_volume_ul']=90;g['substrate_count']=3;g['substrate_3_name']='Third stock';g['increment_concentrations']['increment_1']['SUBSTRATE_3']=.05;g['SOURCE_PLATE_SLOT']='11';g['MEDIA_RESERVOIR_WELLS']['SUBSTRATE_1']='A12';g['MULTI_TIP_SLOT_2']='2';g['ASPIRATE_DEPTH_96PLATE']=.8;g['stock_residual_ul']=50
        result=dispatch({'action':'export','config':g});saved=json.loads(json.dumps(result['experiment_config']));restored=dispatch({'action':'preview','config':saved});self.assertEqual(restored['report']['errors'],[]);self.assertEqual(experiment_config(restored['config']),saved);self.assertEqual(restored['report']['summary'],result['report']['summary'])
        tree=ast.parse(result['protocol']);robot=ast.literal_eval(next(n.value for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='GUI_CONFIG' for t in n.targets)))
        self.assertEqual(json.loads(json.dumps(robot)),{k:saved[k] for k in BASE})
    def test_blocked_export(self):
        g=fixture();g['source_volume_ul']=1
        with self.assertRaises(ValueError):dispatch({'action':'export','config':g})

    def test_dec9_removed_key(self):
        g=fixture();g['RESERVOIR_CELL_TRANSFER_Y_OFFSETS_MM']=[-31.5,-22.5,-13.5,-4.5,4.5,13.5,22.5,31.5]
        self.assertNotIn('RESERVOIR_CELL_TRANSFER_Y_OFFSETS_MM',BASE)
        self.assertNotIn('RESERVOIR_CELL_TRANSFER_Y_OFFSETS_MM',configure(g))
        r=dispatch({'action':'export','config':g})
        self.assertNotIn('RESERVOIR_CELL_TRANSFER_Y_OFFSETS_MM',r['experiment_config'])
        self.assertNotIn('RESERVOIR_CELL_TRANSFER_Y_OFFSETS_MM',r['protocol'])
