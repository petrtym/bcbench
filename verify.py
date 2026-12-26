"""Check the release data offline. Optionally unpack to local/."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

root = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--unpack", action="store_true")
args = parser.parse_args()
manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
names = {"dev-queries.jsonl", "test-queries.jsonl", "dev.jsonl", "test.jsonl", "practitioner.jsonl", "corpus.jsonl"}
with ZipFile(root / "bc-bench-data.zip") as archive:
    if set(archive.namelist()) != names or len(archive.namelist()) != len(names):
        raise ValueError("Unexpected archive members")
    for name in sorted(names):
        data = archive.read(name)
        entry = manifest["files"][name]
        if hashlib.sha256(data).hexdigest() != entry["sha256"]:
            raise ValueError("Digest mismatch for " + name)
        lines = data.splitlines()
        if len(lines) != 1 + entry["items"] or json.loads(lines[0]) != {"canary": manifest["canary"]}:
            raise ValueError("Count or header mismatch for " + name)
        print(name, entry["items"], "OK")
    if args.unpack:
        folder = root / "local"
        folder.mkdir(exist_ok=True)
        for name in sorted(names):
            dest = folder / name
            data = archive.read(name)
            if dest.exists() and dest.read_bytes() == data:
                continue
            with dest.open("xb") as stream:
                stream.write(data)

runs = manifest.get("runs", {})
for name, entry in sorted(runs.items()):
    data = (root / name).read_bytes()
    if hashlib.sha256(data).hexdigest() != entry["sha256"]:
        raise ValueError("Digest mismatch for " + name)
    if len(data.splitlines()) != 1 + entry["items"]:
        raise ValueError("Count mismatch for " + name)
    print(name, entry["items"], "OK")

for name, entry in manifest.get("parquet", {}).items():
    if hashlib.sha256((root / name).read_bytes()).hexdigest() != entry["sha256"]:
        raise ValueError("Parquet digest mismatch for " + name)
    print(name, "OK")
