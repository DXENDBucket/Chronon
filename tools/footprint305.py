"""Extract generation state of every persisted overworld column before the cold reopen."""
from collections import Counter,defaultdict
from pathlib import Path
import argparse
import csv
import gzip
import json
import struct

from revision290_report import nbt,check,write
from walking305_runs import JOBS,lab


def inspect(file):
    rx,rz=map(int,file.stem.split(".")[1:])
    data=file.read_bytes()
    used={0,1}
    for i,offset in enumerate(struct.unpack(">1024I",data[:4096])):
        if not offset:continue
        sector,n=offset>>8,offset&255
        slots=set(range(sector,sector+n))
        check(n and (sector+n)*4096<=len(data) and not slots.intersection(used),"overlap")
        used.update(slots)
        head=4096*sector
        length=4+int.from_bytes(data[head:head+4],"big")
        check(length<=4096*n,"length")
        tag=nbt.compound(nbt.decode(data[head:head+length]))
        x,z=rx*32+i%32,rz*32+i//32
        check(tag[b"xPos"]==(3,struct.pack(">i",x)) and tag[b"zPos"]==(3,struct.pack(">i",z)),"coordinate")
        check(tag[b"DataVersion"]==(3,struct.pack(">i",3955)) and tag[b"Status"][0]==8,"version")
        yield x,z,tag[b"Status"][1].decode("ascii"),length,n


def capture(root,stopped):
    m=json.loads((root/"runs/manifest.json").read_text(encoding="utf8"))
    lines=["job,x,z,status,length,sectors"]
    for job,trial in JOBS.items():
        world=stopped/trial/"world"
        meta=m["worlds"][job]
        check(lab.manifest(world)==meta,"not the stopped snapshot")
        for path in sorted(world.glob("region/*.mca")):
            for item in inspect(path):lines.append(job+","+",".join(map(str,item)))
    raw=("\n".join(lines)+"\n").encode("ascii")
    target=root/"columns.csv.gz"
    if target.exists():check(gzip.decompress(target.read_bytes())==raw,"changed layout")
    else:target.write_bytes(gzip.compress(raw,mtime=0))


def report(root,out):
    tables=defaultdict(list)
    columns={k:{} for k in JOBS}
    with gzip.open(root/"columns.csv.gz","rt",encoding="ascii") as f:
        for r in csv.DictReader(f):
            x,z=key=int(r["x"]),int(r["z"])
            cells=columns[r["job"]]
            check(key not in cells and 5<int(r["length"])<=4096*int(r["sectors"]),"layout")
            cells[key]=r
    for job,cells in columns.items():
        check(all(cells[x,0]["status"]=="minecraft:full" for x in range(0,225,32)),"lost centre")
        counts=Counter(r["status"] for r in cells.values())
        for status,n in sorted(counts.items()):
            tables["generation"].append(dict(job=job,status=status,n=n))
        tables["layout"].append(dict(job=job,count=len(cells),full=counts["minecraft:full"],
            bytes=sum(int(r["length"]) for r in cells.values()),sectors=sum(int(r["sectors"]) for r in cells.values())))
    for key in ("P","L"):
        a,b=columns[key+"0"],columns[key+"1"]
        common=a.keys() & b.keys()
        tables["locations"].append(dict(pair=key,common=len(common),only_original=len(a)-len(common),
            only_experiment=len(b)-len(common),different_stage=sum(a[p]["status"]!=b[p]["status"] for p in common)))
    write(tables,out)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    p.add_argument("--stopped",type=Path,required=True)
    a=p.parse_args()
    capture(a.root,a.stopped)
