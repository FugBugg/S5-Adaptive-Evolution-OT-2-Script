"""Collect useful build error details without uploading anything."""
from pathlib import Path
import sys
import json
root = Path(__file__).resolve().parent
lines = ['Group 6 build failure', 'Stage: ' + ' '.join(sys.argv[1:])]
for name in ('build-environment.log','engine-tests.log','restore.log','publish-console.log','build.log','engine-smoke.log'):
    path = root / name
    if not path.exists():
        continue
    body = path.read_text(encoding='utf-8',errors='replace').splitlines()
    matching = [line for line in body if any(word in line.lower() for word in ('error','exception','failed','traceback','xamlcompiler'))]
    lines.extend(['',f'=== {name} ===',*(matching[:80] or body[-25:])])
for path in (root/'Group6'/'obj').rglob('output.json'):
    try:
        data = json.loads(path.read_text(encoding='utf-8-sig'))
        relevant = {k:v for k,v in data.items() if any(word in k.lower() for word in ('error','diagnostic','log'))} if isinstance(data,dict) else data
        if relevant:
            lines.extend(['',f'=== {path.relative_to(root)} ===',json.dumps(relevant,ensure_ascii=False,indent=2)[:30000]])
    except (OSError,ValueError):
        pass
report = root / 'build-diagnostics.txt'
report.write_text('\n'.join(lines)+'\n',encoding='utf-8')
print('Diagnostic report saved:',report)
