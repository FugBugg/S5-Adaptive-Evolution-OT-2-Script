"""JSON stdin/stdout bridge for the native WinUI application; no web server."""
import json, sys
from exporter import defaults, configure, generate, experiment_config
from planner import plan
from source_import import import_source

def dispatch(request):
    action = request['action']
    if action == 'import_source':
        return {'source': import_source(request['path'], request.get('layout'))}
    if action == 'configuration':
        return {'experiment_config': experiment_config(request['config'])}
    if action == 'defaults':
        g = defaults()
        return {'config': g, 'report': plan(g)}
    if action not in ('preview', 'export'):
        raise ValueError('Unknown action')
    g = configure(request['config'])
    report = plan(g)
    result = {'config': g, 'report': report}
    if action == 'export':
        result['protocol'] = generate(g)
        result['experiment_config'] = experiment_config(g)
    return result

if __name__ == '__main__':
    try:
        result = {'ok': True, 'data': dispatch(json.load(sys.stdin))}
        print(json.dumps(result, allow_nan=False))
    except Exception as exc:
        print(json.dumps({'ok': False, 'error': str(exc)}))
