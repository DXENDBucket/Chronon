"""Offline consistency checks on the recorded evidence. No Minecraft install needed."""
import csv, gzip, hashlib, json, zipfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
results = root/"results"
with zipfile.ZipFile(results/"snapshot.zip") as z:
    snapshot = {item.filename:hashlib.sha256(z.read(item)).hexdigest()
                for item in z.infolist() if not item.is_dir()}

for plan in ["latency", "capacity", "spike"]:
    folder = results/plan
    meta = json.loads((folder/"environment.json").read_text())
    if snapshot != meta["snapshot"]:
        raise ValueError("World snapshot changed")
    if (folder/"plan.csv").read_text()!=(root/"plans"/(plan+".csv")).read_text():
        raise ValueError("Input plan changed")
    for kind in ("src","scripts"):
        for key, expected in meta[kind].items():
            if hashlib.sha256((root/kind/key).read_bytes()).hexdigest()!=expected:
                raise ValueError("Measured source changed: "+key)
    for f in sorted(folder.glob("*.csv.gz")):
        rows=list(csv.DictReader(gzip.open(f,"rt")))
        phase_rows=[r for r in rows if int(r["t"])>=0]
        if not phase_rows or any(int(r["wall_ns"])<=0 or int(r["alloc_B"])<0 or
                int(r["cpu_ns"])<0 or int(r["reused"])>int(r["q"]) for r in phase_rows):
            raise ValueError(f)
    print(plan, "snapshot, input, measured sources and valid counters OK")
