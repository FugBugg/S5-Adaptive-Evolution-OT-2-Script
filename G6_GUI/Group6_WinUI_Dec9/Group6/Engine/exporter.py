"""Export the annotated protocol, replacing only the GUI_CONFIG assignment."""
import ast, copy, pathlib, pprint
from planner import plan
HERE=pathlib.Path(__file__).resolve().parent
SOURCE=(HERE/'wet_run_original.py').read_bytes().decode('utf-8')
TREE=ast.parse(SOURCE)
CONFIG_NODE=next(n for n in TREE.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='GUI_CONFIG' for t in n.targets))
BASE=ast.literal_eval(CONFIG_NODE.value)

def defaults():
    g=copy.deepcopy(BASE)
    g.update(source_volume_ul=100,substrate_count=2,substrate_3_name='Substrate 3',source_plate='Prepared source plate',source_mode='manual',reservoir_residual_ul=0.0,stock_residual_ul=0.0,reservoir_capacity_ul=21000,pipette_min_volume_ul=20)
    return configure(g)

def configure(g):
    old=copy.deepcopy(g); g=copy.deepcopy(BASE); g.update(old)
    if 'increment_concentrations' not in old and all(f'increment_{i}_concentrations' in old for i in (1,2)):
        g['increment_concentrations']={f'increment_{i}':old[f'increment_{i}_concentrations'] for i in (1,2)}
    for k,v in {'substrate_3_name':'Substrate 3','source_plate':'Prepared source plate','source_mode':'manual','reservoir_residual_ul':0,'stock_residual_ul':0,'reservoir_capacity_ul':21000,'pipette_min_volume_ul':20}.items():g.setdefault(k,v)
    # Older projects without a mode retain three substrates when S3 is configured.
    if 'substrate_count' not in old:
        g['substrate_count'] = 3 if (any(t.get('SUBSTRATE_3',0) != 0 for t in g['increment_concentrations'].values()) or g.get('substrate_3_name','Substrate 3') not in ('','Substrate 3')) else 2
    mode=g['substrate_count']
    if type(mode) is not int or mode not in (2,3):
        raise ValueError('Select either two or three substrates.')
    # The source protocol always iterates over all three substrate keys.
    if mode==2:
        for t in g['increment_concentrations'].values():t['SUBSTRATE_3']=0
        g['SUBSTRATE_1_ONLY_concentrations']['SUBSTRATE_3']=0
        # No user entry required for an inactive stock; keep a positive placeholder.
        g['stock_inputs']['SUBSTRATE_3']={'concentration_mol_per_l':1}
    if 'SAFETY_CELLS' not in old and 'SAFETY' in old: g['SAFETY_CELLS']=old['SAFETY']
    # A single shared source-well volume replaces per-parent inputs. For old
    # files with unequal volumes, use the smallest legacy value conservatively.
    if 'source_volume_ul' not in old:
        g['source_volume_ul']=min((p.get('source_volume_ul',100) for p in g['parent_layout']),default=100)
    for p in g['parent_layout']:
        p.pop('source_volume_ul',None);p.pop('source_residual_ul',None);p['source_well']=p['source_well'].strip().upper()
    # The annotated protocol has no import-time volume recalculation. Both
    # lowercase calculation volumes and uppercase transfer volumes are fixed.
    for k in ('media_volume_per_destination_well_ul','cell_volume_per_destination_well_ul',
              'FINAL_DESTINATION_VOLUME_UL','MEDIA_VOLUME_PER_WELL_UL','CELL_VOLUME_PER_WELL_UL','CONTROL_WELLS_PER_CONTROL'):
        g[k]=BASE[k]
    # Legacy GUI projects may have omitted racks 2/3. The annotated run()
    # loads all three unconditionally, so assign missing racks to free slots.
    from planner import SLOTS
    occupied={str(g[k]) for k in SLOTS if g.get(k) is not None}
    for k in ('MULTI_TIP_SLOT_2','MULTI_TIP_SLOT_3'):
        if g.get(k) is None:
            free=[str(i) for i in range(1,12) if str(i) not in occupied]
            if free:
                g[k]=BASE[k] if BASE[k] in free else free[0]
                occupied.add(g[k])
    g['NORMALIZATION_WELLS']=copy.deepcopy(BASE['NORMALIZATION_WELLS']) # legacy unused key
    # Removed in the 9 December source; discard it when loading older projects.
    g.pop('RESERVOIR_CELL_TRANSFER_Y_OFFSETS_MM',None)
    g.pop('MULTI_TIP_SLOT_4',None)
    g.pop('generation_history',None);g.pop('source_generation',None)
    return g

# Only configuration, never calculated reports or imported measurement history.
GUI_SETTINGS = ('source_volume_ul','substrate_count','substrate_3_name',
                'source_plate','source_mode','reservoir_residual_ul','stock_residual_ul',
                'reservoir_capacity_ul','pipette_min_volume_ul')

def experiment_config(g):
    g=configure(g)
    result={k:copy.deepcopy(g[k]) for k in (*BASE,*GUI_SETTINGS)}
    result['parent_layout']=[{k:p[k] for k in ('parent','source_well','od600','columns')} for p in g['parent_layout']]
    return result

def generate(g):
    g=configure(g); report=plan(g)
    if report['errors']: raise ValueError('Resolve blocking checks before export: '+'; '.join(report['errors']))
    robot={k:copy.deepcopy(g[k]) for k in BASE}
    robot['parent_layout']=[{k:p[k] for k in ('parent','source_well','od600','columns')} for p in g['parent_layout']]
    lines=SOURCE.splitlines(keepends=True)
    lines[CONFIG_NODE.lineno-1:CONFIG_NODE.end_lineno]=['GUI_CONFIG = '+pprint.pformat(robot,sort_dicts=False,width=100)+'\n']
    result=''.join(lines)
    compile(result,'protocol.py','exec')
    # Verify exact text preservation on both sides of the assignment, including run().
    new_node=next(n for n in ast.parse(result).body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='GUI_CONFIG' for t in n.targets))
    before=SOURCE.splitlines(keepends=True);after=result.splitlines(keepends=True)
    assert before[:CONFIG_NODE.lineno-1]==after[:new_node.lineno-1]
    assert before[CONFIG_NODE.end_lineno:]==after[new_node.end_lineno:]
    return result
