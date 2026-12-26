"""BC-Bench retrieval evaluation (standalone, Python 3.8+, no dependencies).

Submit id and three ranked arrays: clauses (including appendices), tables, figures.
Use --legacy only for a previously selected single retrieved list.
A retrieved item hits the target if the document matches and
    clause    - the same clause number, or a section that contains it (a returned section is read with its
                sub-clauses, so 5.3 covers 5.3.3); a sub-clause of the target does not count;
    table     - the same table number;
    figure    - the same figure number; for a figure without a number, the same page or the clause it is
                placed under (give "page" or "clause" in the retrieved item);
    appendix  - the appendix itself (its letter), or any clause inside it.
The lenient score also accepts an item listed in `equivalents` (the same text elsewhere in the corpus); the
`judged` score further accepts `judged_relevant` (fragments an LLM judge found equally relevant; not used in the paper).

Reported: hit@1/3/5/10, hit within the budget used in the paper (8 clauses, 5 tables, 4 figures), MRR@10, per
question type and for hard questions by kind, with 95% bootstrap intervals resampled by source record. The numbered mode requires exact kind and number.

    python evaluate.py test.jsonl predictions.jsonl [--json]
"""
import argparse
import json
import random
import re
import sys
from collections import defaultdict

KS = (1, 3, 5, 10)
BUDGET = {"clause": 8, "appendix": 8, "table": 5, "figure": 4}


def read(path):
    out = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                x = json.loads(line)
                if "canary" not in x:
                    out.append(x)
    return out


def family(d):
    """Document designation without the edition year: 'СП 20.13330.2016' -> 'сп 20.13330', 'ГОСТ 8829-2018' -> 'гост 8829'."""
    s = str(d or "").replace("_", " ").replace("ё", "е").replace("*", " ")
    s = re.sub(r"\(.*?\)", " ", s) if re.match(r"\s*(СП|ГОСТ|СНиП|СанПиН|ВСН|МДС|РД|П|P)\b", s) else s
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"^P(?= \d)", "П", s)
    m = re.match(r"^(СП \d+\.\d+)\.\d{4}$", s)
    if m:
        return m.group(1).lower()
    m = re.match(r"^((?:СП|ГОСТ|СНиП|СанПиН|ВСН|МДС|РД|П|ГОСТ Р|ГОСТ ISO|ГОСТ EN|ГОСТ IEC)\b.*\d)-(\d{2}|\d{4})$", s)
    if m:
        return m.group(1).lower()
    return s.lower()


def ref_key(r):
    s = str(r or "").lower().replace("ё", "е").strip()
    s = re.sub(r"^(п\.|пункт|табл\.|таблица|приложение|прил\.|рис\.|рисунок|clause|table|figure|fig\.|appendix|annex)\s*", "", s)
    s = re.sub(r"[\s#].*$", "", s)
    return s.strip(" .")


def hit(t, s):
    if family(s.get("doc")) != family(t["doc"]):
        return False
    tk, sk = t["kind"], s.get("kind")
    if tk == "figure":
        if sk != "figure":
            return False
        if t.get("ref"):
            return ref_key(s.get("ref")) == ref_key(t["ref"])
        if t.get("page") is not None and s.get("page") is not None and str(s.get("page")) == str(t["page"]):
            return True
        return bool(t.get("clause")) and ref_key(s.get("clause")) == ref_key(t["clause"])
    if tk == "table":
        return sk == "table" and ref_key(s.get("ref")) == ref_key(t["ref"])
    if tk == "appendix":
        r = ref_key(s.get("ref"))
        a = ref_key(t["ref"])
        return sk in ("appendix", "clause") and (r == a or r.startswith(a + "."))
    r, c = ref_key(s.get("ref")), ref_key(t["ref"])
    return sk in ("clause", "appendix") and bool(r) and (r == c or c.startswith(r + "."))


def equivalent(eqs, s):
    return any(family(e["doc"]) == family(s.get("doc")) and ref_key(e["ref"]) == ref_key(s.get("ref")) for e in eqs)


MODES = ("strict", "lenient", "judged", "numbered")


def rank(item, retrieved, mode):
    if mode == "numbered":
        t = item["target"]
        return next((i for i, s in enumerate(retrieved[:max(KS)], 1)
                     if s["kind"] == t["kind"] and family(s["doc"]) == family(t["doc"])
                     and ref_key(s.get("ref")) == ref_key(t["ref"])), None)
    eqs = (item.get("equivalents") or []) if mode != "strict" else []
    if mode == "judged":
        eqs = eqs + (item.get("judged_relevant") or [])
    for i, s in enumerate(retrieved[:max(KS)], 1):
        if hit(item["target"], s) or equivalent(eqs, s):
            return i
    return None


def bootstrap(vals, groups, n=1000, seed=7):
    by = defaultdict(list)
    for v, g in zip(vals, groups):
        by[g].append(v)
    keys = list(by)
    rnd = random.Random(seed)
    means = []
    for _ in range(n):
        xs = [v for k in (rnd.choice(keys) for _ in keys) for v in by[k]]
        means.append(sum(xs) / len(xs))
    means.sort()
    return means[int(0.025 * n)], means[int(0.975 * n) - 1]


CHANNELS = {"clauses": ("clause", "appendix"), "tables": ("table",), "figures": ("figure",)}
CHANNEL = {k: c for c, kinds in CHANNELS.items() for k in kinds}


def score(gold, preds, legacy=False):
    ids = {x["id"] for x in gold}
    if len(ids) != len(gold):
        raise ValueError("Duplicate reference ID")
    pred = {}
    fields = {"retrieved": tuple(CHANNEL)} if legacy else CHANNELS
    for p in preds:
        key = p["id"]
        if key in pred or key not in ids or set(p) != {"id", *fields}:
            raise ValueError("Unexpected fields, duplicate or unknown ID: " + str(key))
        for field, kinds in fields.items():
            if not isinstance(p[field], list) or any(
                not isinstance(s, dict) or s.get("kind") not in kinds or
                not isinstance(s.get("doc"), str) or not s["doc"].strip() for s in p[field]
            ):
                raise ValueError("Invalid " + field + " for " + str(key))
        pred[key] = p
    rows = []
    for it in gold:
        channel = "retrieved" if legacy else CHANNEL[it["target"]["kind"]]
        ret = pred.get(it["id"], {}).get(channel, [])
        for mode in MODES:
            if mode == "numbered" and not ref_key(it["target"].get("ref")):
                continue
            r = rank(it, ret, mode)
            part = it["type"] if it["type"] != "hard" else "hard"
            rows.append({"mode": mode, "part": part, "hard": (it.get("hard") or {}).get("kind"), "doc": it["source_doc_id"],
                         "rank": r, "budget": BUDGET[it["target"]["kind"]]})
    out = {"questions": len(gold), "answered": sum(1 for it in gold if it["id"] in pred)}
    for mode in MODES:
        rs = [r for r in rows if r["mode"] == mode]
        cells = {"all": rs}
        for part in ("text", "table", "figure", "hard"):
            cells[part] = [r for r in rs if r["part"] == part]
        for hk in ("same_code", "cross_code", "table_cell"):
            cells["hard/" + hk] = [r for r in rs if r["hard"] == hk]
        res = {}
        for name, xs in cells.items():
            if not xs:
                continue
            m = {"n": len(xs)}
            for k in KS:
                m[f"hit@{k}"] = sum(1 for r in xs if r["rank"] and r["rank"] <= k) / len(xs)
            b = [1.0 if r["rank"] and r["rank"] <= r["budget"] else 0.0 for r in xs]
            m["hit@budget"] = sum(b) / len(b)
            m["hit@budget_ci95"] = bootstrap(b, [r["doc"] for r in xs])
            m["mrr@10"] = sum(1.0 / r["rank"] for r in xs if r["rank"]) / len(xs)
            res[name] = m
        out[mode] = res
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("gold")
    ap.add_argument("predictions")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--legacy", action="store_true")
    a = ap.parse_args()
    rep = score(read(a.gold), read(a.predictions), a.legacy)
    if a.json:
        print(json.dumps(rep, ensure_ascii=False, indent=1))
        return
    print(f"questions {rep['questions']}, with predictions {rep['answered']}")
    for mode in MODES:
        print(f"\n{mode}")
        print(f"{'part':18}{'n':>7}" + "".join(f"{'hit@' + str(k):>9}" for k in KS) + f"{'budget':>9}{'95% CI':>16}{'MRR':>8}")
        for name, m in rep[mode].items():
            lo, hi = m["hit@budget_ci95"]
            print(f"{name:18}{m['n']:>7}" + "".join(f"{100 * m['hit@' + str(k)]:>9.1f}" for k in KS)
                  + f"{100 * m['hit@budget']:>9.1f}{f'{100 * lo:.1f}-{100 * hi:.1f}':>16}{m['mrr@10']:>8.3f}")


if __name__ == "__main__":
    sys.exit(main())
