import ast, unittest
from exporter import defaults, configure, generate, BASE
from planner import plan, SLOTS, CONDS
from test_planner import fixture
from engine import dispatch

class SummaryTests(unittest.TestCase):
    def test_two_default(self):
        g=defaults();self.assertEqual(g['substrate_count'],2)
        self.assertEqual([r['key'] for r in plan(g)['summary']['stock_rows']],['SUBSTRATE_1','SUBSTRATE_2','BUFFER'])
    def test_switch_off_third(self):
        g=fixture();g['substrate_count']=3
        g['increment_concentrations']['increment_1']['SUBSTRATE_3']=.05
        g['increment_concentrations']['increment_2']['SUBSTRATE_3']=.06
        g['stock_inputs']['SUBSTRATE_3']['concentration_mol_per_l']=.5
        self.assertGreater(plan(configure(g))['stock_totals']['SUBSTRATE_3'],0)
        g['substrate_count']=2;g=configure(g)
        self.assertEqual(g['stock_inputs']['SUBSTRATE_3']['concentration_mol_per_l'],1)
        self.assertTrue(all(t['SUBSTRATE_3']==0 for t in g['increment_concentrations'].values()))
        self.assertEqual(plan(g)['stock_totals']['SUBSTRATE_3'],0)
        g['substrate_count']=3;g=configure(g)
        self.assertEqual(g['increment_concentrations']['increment_1']['SUBSTRATE_3'],0)
    def test_three_mode(self):
        g=fixture();g['substrate_count']=3;g['substrate_3_name']='Third stock';g['increment_concentrations']['increment_1']['SUBSTRATE_3']=.05
        r=dispatch({'action':'preview','config':g})['report']
        self.assertEqual(r['stage_errors'][1],[])
        self.assertEqual(r['summary']['stock_rows'][2]['name'],'Third stock')
        self.assertAlmostEqual(r['summary']['stock_rows'][2]['required_ul'],260)
    def test_legacy_mode(self):
        g=fixture();g.pop('substrate_count');self.assertEqual(configure(g)['substrate_count'],2)
        g['increment_concentrations']['increment_2']['SUBSTRATE_3']=.1;self.assertEqual(configure(g)['substrate_count'],3)
    def test_invalid_mode(self):
        g=fixture();g['substrate_count']=4
        with self.assertRaises(ValueError):configure(g)
    def test_stock_load_includes_all_buffer(self):
        g=fixture();g['stock_residual_ul']=125;g['MEDIA_RESERVOIR_SLOT']='11';g['MEDIA_RESERVOIR_WELLS']['BUFFER']='A12';r=plan(configure(g));s=r['summary']
        row=next(x for x in s['stock_rows'] if x['key']=='BUFFER')
        expected=sum(m['amounts']['BUFFER'] for m in r['mixes'].values())+sum(n['buffer_ul'] for n in r['normalization'])+4*g['CELL_VOLUME_PER_WELL_UL']
        self.assertAlmostEqual(row['required_ul'],expected);self.assertAlmostEqual(row['loading_ul'],expected+125)
        self.assertEqual((row['slot'],row['well']),('11','A12'))
    def test_summary_counts(self):
        g=fixture();g['MULTI_TIP_SLOT_3']='3';s=plan(g)['summary']
        self.assertEqual((s['multi_tips'],s['single_tips'],s['total_tips']),(48,9,57));self.assertEqual((s['minimum_multi_racks'],s['configured_multi_racks']),(1,3));self.assertEqual((s['plate_count'],s['reservoir_count']),(4,2));self.assertEqual(len(s['deck']),10)
        self.assertIn({'slot':'3','role':'Multichannel tip rack 3'},s['deck'])
    def test_export_modes(self):
        for mode in (2,3):
            g=fixture();g['substrate_count']=mode;g['increment_concentrations']['increment_1']['SUBSTRATE_3']=.05
            tree=ast.parse(generate(g));cfg=ast.literal_eval(next(n.value for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='GUI_CONFIG' for t in n.targets)))
            self.assertEqual(set(cfg),set(BASE));self.assertEqual(cfg['increment_concentrations']['increment_1']['SUBSTRATE_3'],.05 if mode==3 else 0)
    def test_inactive_channel_no_loading_allowance(self):
        g=fixture();g['stock_residual_ul']=100;self.assertEqual(plan(g)['stock_loading']['SUBSTRATE_3'],0)

if __name__=='__main__':unittest.main()
