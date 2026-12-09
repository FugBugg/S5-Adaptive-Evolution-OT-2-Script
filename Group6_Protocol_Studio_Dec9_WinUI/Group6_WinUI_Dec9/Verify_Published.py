"""Verify native publish files and the exact subprocess contract used by WinUI."""
import json, pathlib, subprocess, sys, ast

def call(engine, request, expected=True):
    p=subprocess.run([sys.executable,str(engine/'engine.py')],input=json.dumps(request),text=True,encoding='utf-8',capture_output=True,check=True,cwd=engine)
    response=json.loads(p.stdout)
    assert response['ok'] is expected, response
    return response.get('data',response)

def main(root):
    root=pathlib.Path(root).resolve()
    for path in ('Group6.exe','Group6.dll','Engine/engine.py','Engine/planner.py','Engine/source_import.py','Engine/exporter.py','Engine/wet_run_original.py'):
        assert (root/path).is_file(), f'Missing publish output: {path}'
    engine=root/'Engine'
    data=call(engine,{'action':'defaults'});g=data['config']
    assert g['stock_inputs']['SUBSTRATE_1']['concentration_mol_per_l']==1
    assert g['increment_concentrations']['increment_1']['SUBSTRATE_1']==.45
    assert data['report']['errors'], 'Supplied default configuration must be flagged'
    call(engine,{'action':'export','config':g},False)
    for parent in g['parent_layout']:parent['od600']=4
    g['RESERVOIR_MIX_VOLUME_UL']=100
    data=call(engine,{'action':'preview','config':g})
    assert not data['report']['errors'],data['report']['errors']
    out=call(engine,{'action':'export','config':g})
    ast.parse(out['protocol']);compile(out['protocol'],'protocol.py','exec')
    assert out['report']['occupied']==32
    print('Published files, default rejection, valid preview and standalone Python export verified.')
if __name__=='__main__':main(sys.argv[1])
