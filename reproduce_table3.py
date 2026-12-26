"""Recompute Table 3 of the paper (citation expansion on test) from runs/test-hits.csv.

Python 3.8+, standard library only. For every rule the script prints hit@k on all, hard and other test questions,
the gains and losses relative to No hop, the exact two-sided McNemar p-value and a 95% bootstrap interval of the
difference in percentage points. The bootstrap resamples code families (column `cluster`: one code across its
editions), which can differ from source-record intervals in the paper.

    python reproduce_table3.py runs/test-hits.csv [--draws 2000] [--seed 42]

Each row of the CSV is one test question. A rule column is 1 when the rule's final lists (8 clauses, 5 tables,
4 figures) contain the target under the paper's internal matching, 0 otherwise. The paper's evaluator for new
systems is evaluate.py; see FORMAT.md for how the two matchings differ.
"""
import argparse
import csv
import math
import random
from collections import defaultdict

RULES = [('none', 'No hop'), ('direct3', 'Direct (3)'), ('direct5', 'Direct (5)'), ('ce5', 'CE (5)'),
         ('sar', 'SAR (5)'), ('race5', 'RACE (5)'), ('race_seeds', 'RACE + seeds'),
         ('retry', 'BM25 retry'), ('unified', 'Unified RACE'), ('sequential', 'Sequential')]


def mcnemar(gain, loss):
    """Exact two-sided McNemar test: binomial test of gain against gain + loss at p = 0.5."""
    n = gain + loss
    if n == 0:
        return 1.0
    k = min(gain, loss)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def bootstrap(rows, rule, draws, rng):
    """95% interval of the hit@k difference (points) when code families are resampled with replacement."""
    by = defaultdict(lambda: [0, 0])
    for r in rows:
        c = by[r['cluster']]
        c[0] += 1
        c[1] += r[rule] - r['none']
    groups = list(by.values())
    out = []
    for _ in range(draws):
        n = d = 0
        for _ in range(len(groups)):
            g = groups[rng.randrange(len(groups))]
            n += g[0]
            d += g[1]
        out.append(100 * d / n)
    out.sort()
    return out[int(0.025 * draws)], out[int(0.975 * draws) - 1]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('csv')
    ap.add_argument('--draws', type=int, default=2000)
    ap.add_argument('--seed', type=int, default=42)
    a = ap.parse_args()
    with open(a.csv, encoding='utf-8') as f:
        rows = [{**r, **{k: int(r[k]) for k, _ in RULES}, 'hard': int(r['hard'])} for r in csv.DictReader(f)]
    rng = random.Random(a.seed)
    subsets = [('all', rows), ('hard', [r for r in rows if r['hard']]), ('other', [r for r in rows if not r['hard']])]
    for name, sub in subsets:
        print(f'\n{name}: {len(sub)} questions')
        print(f'{"Rule":14s} {"hit@k":>7s} {"gained":>7s} {"lost":>6s} {"diff":>7s} {"95% CI":>17s} {"McNemar p":>10s}')
        for rule, label in RULES:
            hits = sum(r[rule] for r in sub)
            pct = 100 * hits / len(sub)
            if rule == 'none':
                print(f'{label:14s} {pct:7.2f}')
                continue
            gain = sum(r[rule] > r['none'] for r in sub)
            loss = sum(r[rule] < r['none'] for r in sub)
            diff = 100 * (gain - loss) / len(sub)
            lo, hi = bootstrap(sub, rule, a.draws, rng)
            print(f'{label:14s} {pct:7.2f} {gain:7d} {loss:6d} {diff:+7.2f} [{lo:+6.2f}, {hi:+6.2f}] {mcnemar(gain, loss):10.3g}')


if __name__ == '__main__':
    main()
