import unittest, ast, math, copy
from exporter import defaults,configure,generate,SOURCE,TREE,BASE,CONFIG_NODE
from planner import plan,CONDS,targets_for

def fixture():
    # Synthetic software-only configuration, not a wet-run recommendation.
    g=defaults();
    for parent in g['parent_layout']:parent['od600']=4
    g['RESERVOIR_MIX_VOLUME_UL']=100
    return configure(g)

class PlannerTests(unittest.TestCase):
    def test_defaults(self):
        g=defaults();r=plan(g);self.assertEqual(g['ASPIRATE_DEPTH_96PLATE'],1);self.assertEqual(g['MIX_REPETITIONS_RESERVOIR'],3);self.assertEqual(len(g['parent_layout']),3);self.assertEqual(g['ASPIRATE_RATE_FOR_POOLING'],.2)
        self.assertEqual([list(targets_for(g,k).values()) for k in CONDS],[[.45,.2,0],[.35,.3,0],[.45,0,0]])
        self.assertEqual([r['mixes'][k]['batch_ul'] for k in CONDS],[4160,4160,2880]);self.assertEqual(r['occupied'],32)
        self.assertEqual(r['stock_totals']['SUBSTRATE_1'],5780);self.assertEqual(r['stock_totals']['SUBSTRATE_2'],2600);self.assertEqual(r['stock_totals']['BUFFER'],3980)
    def test_default_blocked(self):
        r=plan(defaults());self.assertTrue(any('available' in e for e in r['errors']));self.assertEqual(sum('available' in e for e in r['stage_errors'][0]),3)
        with self.assertRaises(ValueError):generate(defaults())
    def test_normalization(self):
        r=plan(defaults());x=r['normalization'][0];self.assertEqual(x['count'],20);self.assertEqual(x['batch_ul'],480);self.assertEqual(x['parent_ul'],120);self.assertEqual(x['buffer_ul'],360);self.assertEqual(x['per_normalization_well_ul'],60);self.assertEqual(x['remaining_per_well_ul'],20);self.assertEqual(x['pooled_ul'],160);self.assertEqual(x['normalization_well'],'A1:H1')
    def test_valid_fixture(self):
        r=plan(fixture());self.assertEqual(r['errors'],[]);self.assertEqual(r['normalization'][0]['parent_ul'],30)
    def test_media(self):
        g=fixture();r=plan(g)
        for k,m in r['mixes'].items():
            self.assertAlmostEqual(sum(m['amounts'].values()),m['batch_ul']);self.assertAlmostEqual(sum(m['per_well'].values()),80)
            for s in ('SUBSTRATE_1','SUBSTRATE_2','SUBSTRATE_3'):self.assertAlmostEqual(m['per_well'][s]*g['stock_inputs'][s]['concentration_mol_per_l']/100,targets_for(g,k)[s])
    def test_source_function_parity(self):
        g=fixture();r=plan(g);node=next(x for x in TREE.body if isinstance(x,ast.FunctionDef) and x.name=='media_mix_calculation');ns={};exec(compile(ast.Module(body=[node],type_ignores=[]),'source_func','exec'),ns)
        for k in CONDS:
            key='increment_concentrations' if k!=CONDS[2] else k;n=k.removesuffix('_concentrations') if k!=CONDS[2] else None
            expected=ns['media_mix_calculation'](g,key,n);self.assertEqual(expected,r['mixes'][k]['amounts'])
    def test_layout(self):
        r=plan(defaults());self.assertEqual(r['plate']['A1'],'P1');self.assertEqual(r['plate']['H1'],'P1');self.assertEqual(r['plate']['A4'],'Negative');self.assertEqual(r['plate']['B4'],'Negative');self.assertEqual(r['plate']['C4'],'Positive P1');self.assertEqual(r['plate']['D4'],'Positive P1');self.assertEqual(r['plate']['A5'],'Unused')
    def test_separate_normalization_columns(self):
        g=fixture();g['parent_layout']=g['parent_layout'][:2];r=plan(configure(g));self.assertEqual([x['normalization_well'] for x in r['normalization']],['A1:H1','A2:H2']);self.assertEqual(r['plate']['A3'],'Negative')
    def test_fixed_volumes(self):
        g=defaults()
        for p in g['parent_layout']:p['od600']=.2
        g=configure(g);self.assertEqual(g['cell_volume_per_destination_well_ul'],20);self.assertEqual(g['media_volume_per_destination_well_ul'],80)
        self.assertTrue(any('cannot be achieved' in e for e in plan(g)['errors']))
    def test_higher_od_reduces_source_requirement(self):
        g=defaults();g['source_volume_ul']=120
        self.assertEqual(plan(g)['normalization'][0]['parent_ul'],120)
        for p in g['parent_layout']:p['od600']=1.5
        r=plan(configure(g));self.assertEqual(r['normalization'][0]['parent_ul'],80);self.assertEqual(r['stage_errors'][0],[])
    def test_duplicate_slot(self):
        g=fixture();g['NORMALIZATION_PLATE_SLOT']=g['SOURCE_PLATE_SLOT'];self.assertTrue(any('Deck slots' in e for e in plan(g)['errors']))
    def test_duplicate_parent(self):
        g=fixture();p=copy.deepcopy(g['parent_layout'][0]);p.update(parent=2,columns=[2]);g['parent_layout'].append(p);self.assertTrue(any('unique' in e for e in plan(g)['errors']))
    def test_positive_only(self):
        g=fixture();g[CONDS[2]]['SUBSTRATE_2']=.01;self.assertTrue(any('only substrate 1' in e for e in plan(g)['errors']))
    def test_buffer_overflow(self):
        g=fixture();g['increment_concentrations']['increment_1']['SUBSTRATE_1']=1;self.assertTrue(any('exceed available media' in e for e in plan(g)['errors']))
    def test_export_preserves_functions(self):
        out=generate(fixture());compile(out,'protocol.py','exec')
        orig={n.name:ast.dump(n) for n in TREE.body if isinstance(n,ast.FunctionDef)}
        new={n.name:ast.dump(n) for n in ast.parse(out).body if isinstance(n,ast.FunctionDef)}
        self.assertEqual(orig,new);self.assertEqual(len(new),17)
        node=next(n for n in ast.parse(out).body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='GUI_CONFIG' for t in n.targets))
        a=SOURCE.splitlines(keepends=True);b=out.splitlines(keepends=True)
        self.assertEqual(a[:CONFIG_NODE.lineno-1],b[:node.lineno-1]);self.assertEqual(a[CONFIG_NODE.end_lineno:],b[node.end_lineno:])
        self.assertNotIn("'generation_history':",out)
    def test_pooling(self):
        g=fixture();g['SAFETY_CELLS']=1.1;self.assertTrue(any('pooling withdraws' in e for e in plan(g)['errors']))
    def test_stock_loading(self):
        g=fixture();g['stock_residual_ul']=100;r=plan(g);self.assertEqual(r['stock_loading']['SUBSTRATE_1']-r['stock_totals']['SUBSTRATE_1'],100);self.assertEqual(r['stock_loading']['SUBSTRATE_3'],0)
    def test_pipette_tips(self):
        r=plan(defaults());self.assertEqual(r['multi_tip_sets'],6);self.assertEqual(r['single_tips'],9)
    def test_legacy_concentration(self):
        g=defaults();old=g.pop('increment_concentrations');g['increment_1_concentrations']=old['increment_1'];g['increment_2_concentrations']=old['increment_2'];self.assertEqual(configure(g)['increment_concentrations'],old)
    def test_stage_one_does_not_block_on_stock_or_hardware(self):
        g=fixture();g['increment_concentrations']['increment_1']['SUBSTRATE_2']=.001;g['NORMALIZATION_PLATE_SLOT']=g['SOURCE_PLATE_SLOT'];r=plan(g)
        self.assertEqual(r['stage_errors'][0],[]);self.assertTrue(any('pipette range' in e for e in r['stage_errors'][1]));self.assertTrue(any('Deck slots' in e for e in r['stage_errors'][2]))
    def test_zero_stock_transfer_not_blocked(self):
        g=fixture();r=plan(g);self.assertEqual(r['stage_errors'][1],[]);self.assertEqual(r['mixes'][CONDS[0]]['amounts']['SUBSTRATE_3'],0)
    def test_subminimum_stock_stroke(self):
        g=fixture();g['increment_concentrations']['increment_1']['SUBSTRATE_2']=.001;r=plan(g);self.assertTrue(any('SUBSTRATE_2' in e and 'pipette range' in e for e in r['stage_errors'][1]));self.assertEqual(r['stage_errors'][0],[])
    def test_exact_minimum_stock_stroke(self):
        g=fixture();g['increment_concentrations']['increment_1']['SUBSTRATE_2']=20/650;r=plan(g);self.assertAlmostEqual(r['mixes'][CONDS[0]]['per_channel_stroke_ul']['SUBSTRATE_2'],20);self.assertEqual(r['stage_errors'][1],[])
    def test_tiny_positive_stock_stroke(self):
        g=fixture();g['increment_concentrations']['increment_1']['SUBSTRATE_2']=1e-12;r=plan(g);self.assertTrue(any('SUBSTRATE_2' in e and 'pipette range' in e for e in r['stage_errors'][1]))
    def test_stage_errors_cover_export_errors(self):
        g=defaults();g['increment_concentrations']['increment_1']['SUBSTRATE_2']=.001;g['NORMALIZATION_PLATE_SLOT']=g['SOURCE_PLATE_SLOT'];r=plan(g);self.assertCountEqual(r['errors'],sum(r['stage_errors'],[]))
    def test_changed_positions_exported(self):
        g=fixture();g['SOURCE_PLATE_SLOT'],g['NORMALIZATION_PLATE_SLOT']=g['NORMALIZATION_PLATE_SLOT'],g['SOURCE_PLATE_SLOT'];g['MEDIA_RESERVOIR_WELLS']['SUBSTRATE_1']='A12';out=generate(g);cfg=next(x for x in ast.parse(out).body if isinstance(x,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='GUI_CONFIG' for t in x.targets));exported=ast.literal_eval(cfg.value);self.assertEqual(exported['SOURCE_PLATE_SLOT'],'9');self.assertEqual(exported['MEDIA_RESERVOIR_WELLS']['SUBSTRATE_1'],'A12')
    def test_source_volume_no_residual(self):
        g=fixture();g.pop('source_volume_ul');p=g['parent_layout'][0];p.update(source_volume_ul=30,source_residual_ul=20);g=configure(g)
        self.assertNotIn('source_residual_ul',g['parent_layout'][0]);self.assertEqual(plan(g)['normalization'][0]['recoverable_ul'],30)
        self.assertFalse(any('available' in e for e in plan(g)['stage_errors'][0]))
    def test_required_tip_racks(self):
        g=fixture();self.assertEqual(plan(g)['multi_tip_capacity'],36)
        self.assertEqual(g['MULTI_TIP_SLOT_2'],'2');self.assertEqual(g['MULTI_TIP_SLOT_3'],'3')
        g['MULTI_TIP_SLOT_3']=None;self.assertTrue(any('Deck slots' in e for e in plan(g)['errors']))
        g=configure(g);self.assertEqual(g['MULTI_TIP_SLOT_3'],'3')
        g['MULTI_TIP_SLOT_3']='4';self.assertTrue(any('Deck slots' in e for e in plan(g)['errors']))
    def test_legacy_rack_slot_migration(self):
        g=fixture();g['MULTI_TIP_SLOT_2']=None;g['MULTI_TIP_SLOT_3']=None;g['SOURCE_PLATE_SLOT']='2';g=configure(g)
        self.assertEqual(plan(g)['errors'],[]);self.assertEqual(len(set(g[k] for k in __import__('planner').SLOTS)),10)
    def test_required_rack_loading(self):
        # Exercise exact exported run() hardware setup with mocked protocol and no transfers.
        g=fixture();output=generate(g);tree=ast.parse(output)
        run=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='run');run.args.args[0].annotation=None
        class Pipette:
            def pick_up_tip(self):pass
            def drop_tip(self):pass
        class Robot:
            def __init__(self):self.slots=[];self.racks=[]
            def load_labware(self,name,slot,**kwargs):self.slots.append(slot);return slot
            def load_instrument(self,name,mount,tip_racks):self.racks.append(tip_racks);return Pipette()
            def pause(self,*args):pass
        ns={k.name:(lambda *args,**kwargs:{}) for k in TREE.body if isinstance(k,ast.FunctionDef)}
        import json
        ns.update(GUI_CONFIG=g,json=json)
        exec(compile(ast.Module(body=[run],type_ignores=[]),'mock_run','exec'),ns)
        robot=Robot();ns['run'](robot)
        self.assertEqual(robot.racks[0],['1','2','3']);self.assertNotIn(None,robot.slots);self.assertEqual(len(robot.slots),len(set(robot.slots)))
if __name__=='__main__':unittest.main()
