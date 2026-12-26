"""Descriptive test comparisons. A family is seen if it occurs as a dev target."""
import csv
import json
from pathlib import Path
from zipfile import ZipFile
from evaluate import family

root = Path(__file__).resolve().parent
with (root/'runs/test-hits.csv').open(encoding='utf-8') as f:
    rows = {r['id']: r for r in csv.DictReader(f)}
with ZipFile(root/'bc-bench-data.zip') as archive:
    def gold(split):
        with archive.open(split+'.jsonl') as f:
            next(f)
            yield from map(json.loads, f)
    seen = {family(x['target']['doc']) for x in gold('dev')}
    test = []
    for x in gold('test'):
        row = rows.pop(x['id'])
        row['path'] = (x.get('hard') or {}).get('kind', 'ordinary')
        row['seen'] = family(x['target']['doc']) in seen
        test.append(row)
assert not rows and len(test) == 49615
groups = {'all': test, 'hard': [r for r in test if r['hard']=='1']}
for kind in ('ordinary','same_code','cross_code','table_cell'):
    groups[kind] = [r for r in test if r['path']==kind]
for seen in (True,False):
    groups['dev_target='+str(seen)] = [r for r in test if r['seen']==seen]
print('reference group n reference_pct sequential_pct gained lost net')
for ref in ('none','retry','unified','race_seeds'):
    for name, g in groups.items():
        changes = [int(x['sequential']) - int(x[ref]) for x in g]
        scores = [100*sum(int(x[k]) for x in g)/len(g) for k in (ref,'sequential')]
        print(ref,name,len(g),*(f'{s:.2f}' for s in scores),changes.count(1),changes.count(-1),sum(changes))
