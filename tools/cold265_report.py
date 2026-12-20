"""Check the frozen input, real saved block, physical stock, delivery and re-open."""
import csv
from collections import defaultdict

import cold265_runs as d
import fixed257_report as prev
from fixed257_report import check,cli,write
from terrain255 import unpack


def marker(raw):
    tags=d.r.nbt.compound(d.r.nbt.decode(raw))
    layer,=[v for v in tags[b"sections"][1][1] if v[b"Y"]==(1,b"\xfc")]
    data=layer[b"block_states"][1]
    names=[v[b"Name"][1] for v in data[b"palette"][1][1]]
    check(2<=len(names)<=16,"unexpected palette")
    # Y=-60, X=Z=0 within the first section. Four bits per entry, no word crossing.
    words=data[b"data"][1]
    index=int.from_bytes(words[512:520],"big")&15
    return names[index].decode("ascii")


def report(root,out):
    with d.protocol():prev.report(root,out)
    t=defaultdict(list)
    path=root/"runs"
    check((path/"restart.txt").read_text().strip()=="[Server] RESTORED_NEW","restart")
    for group,mode in d.KIND.items():
        j=group+"_burst"
        check((path/(j+".log.txt")).read_text().count("[Server] PREVIEW_NEW")==1,"new site")
        with (path/(j+"-proof.csv")).open() as f:proof=list(csv.DictReader(f))
        check(bool(proof)==(mode!="B"),"baseline")
        for v in proof:
            check(v["mode"]==mode and v["old"]==v["aborted"]==v["workerSuspect"]=="0" and
                  int(v["skip"])==int(mode=="E")*int(v["eligible"]),"scope")
            t["proof"].append(dict(job=j,**v))
        if proof:
            check(any(v["rx"]=="16" and v["rz"]=="0" and v["eligible"]=="1" for v in proof),"empty target")
    for j in [k+"_burst" for k in d.KIND]+["confirm"]:
        raw=(path/(j+"-new.bin")).read_bytes()
        row=unpack(raw,512)
        item=marker(raw)
        check(item==d.BLOCK and row["status"]=="minecraft:full","block")
        t["marker"].append(dict(job=j,**row,block=item))
    write(t,out)


if __name__=="__main__":cli(report)
