"""Locate the reproducible spike independently of high query pressure."""
from pathlib import Path
import csv, gzip, statistics, sys

def report(parent):
    lines=[]
    for folder,phase in (("latency","natural"),("spike","save")):
        for file in sorted((parent/folder).glob("*.csv.gz")):
            with gzip.open(file,"rt") as f:
                rows=[r for r in csv.DictReader(f) if r["phase"]==phase and int(r["t"])>=0]
            offset=60
            for name,n,q,d,p,w,k in csv.reader((file.parent/"plan.csv").read_text().splitlines()):
                offset+=int(w)
                if name==phase: break
                offset+=int(k)
            event = next(r for r in rows if int(r["t"])+offset==6000)
            other=[int(r["wall_ns"]) for r in rows if r!=event]
            lines.append([folder,file.name,phase,event["t"],int(event["wall_ns"])/1000,
                          statistics.median(other)/1000,max(other)/1000,event["alloc_B"]])
    with (parent/"spike"/"comparison.csv").open("w",newline="") as f:
        writer=csv.writer(f)
        writer.writerow(["plan","run","phase","t","tick6000_us","other_p50_us","other_max_us","tick6000_alloc_B"])
        writer.writerows(lines)

if __name__=="__main__":
    parent=Path(sys.argv[1])
    report(parent)
    if len(sys.argv)>2:
        log=Path(sys.argv[2]).read_text(encoding="utf8",errors="replace")
        excerpts=[s for s in log.splitlines() if "Autosave" in s]
        if not excerpts:
            raise ValueError("No autosave log found")
        (parent/"spike"/"autosave.txt").write_text("\n".join(excerpts)+"\n",encoding="utf8")
