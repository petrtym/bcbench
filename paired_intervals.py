"""Source-record bootstrap for sequential RACE, test only. Requires NumPy."""
import csv
from pathlib import Path
import numpy as np

with (Path(__file__).parent/'runs/test-hits.csv').open(encoding='utf-8') as f:
    rows = list(csv.DictReader(f))
order = {r['source_doc_id']: int(r['source_order']) for r in rows}
assert len(order)==len(set(order.values()))==1822
print('subset reference delta_pp lower upper')
for subset, flag in [('all',None),('hard','1'),('ordinary','0')]:
    group = [r for r in rows if flag is None or r['hard']==flag]
    ids, index = np.unique([order[r['source_doc_id']] for r in group],return_inverse=True)
    n = np.bincount(index)
    delta = np.stack([np.bincount(index, weights=[int(r['sequential'])-int(r[k]) for r in group])
                      for k in ('none','retry','unified','race_seeds')])
    rng = np.random.default_rng(42)
    draws = []
    for _ in range(50):
        ix = rng.integers(len(ids),size=(100,len(ids)))
        draws.append(100*delta[:,ix].sum(axis=2)/n[ix].sum(axis=1))
    limits = np.quantile(np.concatenate(draws,axis=1),[.025,.975],axis=1)
    for k, point, (lo, hi) in zip(('none','retry','unified','race_seeds'),100*delta.sum(axis=1)/n.sum(),limits.T):
        print(subset,k,f'{point:+.4f} {lo:+.4f} {hi:+.4f}')
