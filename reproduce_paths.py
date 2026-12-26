"""Reproduce the test columns of Table 17 from the public test labels and paired decisions."""
import csv
import json
from pathlib import Path
from zipfile import ZipFile

root = Path(__file__).resolve().parent
with (root / "runs/test-hits.csv").open(encoding="utf-8") as f:
    rows = list(csv.DictReader(f))
hits = {row["id"]: row for row in rows}
assert len(hits) == len(rows) == 49615
counts = {kind: [0, 0, 0] for kind in ("same_code", "cross_code", "table_cell")}
with ZipFile(root / "bc-bench-data.zip") as z, z.open("test.jsonl") as stream:
    assert "canary" in json.loads(next(stream))
    for line in stream:
        item = json.loads(line)
        row = hits.pop(item["id"])
        assert row["source_doc_id"] == item["source_doc_id"]
        assert (item["type"] == "hard") == (row["hard"] == "1")
        if item["type"] == "hard":
            c = counts[item["hard"]["kind"]]
            delta = int(row["race_seeds"]) - int(row["none"])
            c[0] += 1
            c[1] += delta > 0
            c[2] += delta < 0
assert not hits
counts["all_hard"] = [sum(col) for col in zip(*counts.values())]
print("path n gained lost delta_pp")
for kind, (n, gain, loss) in counts.items():
    print(kind, n, gain, loss, f"{100 * (gain - loss) / n:+.2f}")

with (root / "runs/test-ablation.csv").open(encoding="utf-8") as f:
    ablation = {row["id"]: row for row in csv.DictReader(f)}
assert set(ablation) == {row["id"] for row in rows}
print("rule subset gained lost net")
for rule in ["fixed_threshold", "risk_last", "race5", "race_seeds", "race_seeds_lambda2"]:
    for subset, value in [("all", None), ("hard", "1"), ("other", "0")]:
        changes = [int(row[rule] if rule in row else ablation[row["id"]][rule]) - int(row["none"])
                   for row in rows if value is None or row["hard"] == value]
        print(rule, subset, changes.count(1), changes.count(-1), sum(changes))
