"""Copy compact review evidence; retain hashes/paths of the complete raw record."""
import argparse
import hashlib
import json
import pathlib
import shutil

p = argparse.ArgumentParser()
p.add_argument("--source", required=True)
a = p.parse_args()
source = pathlib.Path(a.source)
target = pathlib.Path(__file__).resolve().parent / "evidence"
target.mkdir(exist_ok=True)
index = []
for src in sorted(source.rglob("*")):
    if not src.is_file():
        continue
    relative = src.relative_to(source)
    data = src.read_bytes()
    copied = src.name != "http.jsonl" and "export" not in src.name and len(data) <= 2_000_000
    if copied:
        dest = target / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dest)
    index.append(dict(path=str(src), bytes=len(data), sha256=hashlib.sha256(data).hexdigest(), committed_copy=str(relative) if copied else None))
(target / "raw-evidence-index.json").write_text(json.dumps(index, indent=2))
print(json.dumps(dict(raw_files=len(index), compact_files=sum(x["committed_copy"] is not None for x in index))))
