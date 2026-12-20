"""Independent disk and live checks across a clean cold boot, for each paid world."""
from qa_pointer import sources_match
from collections import defaultdict
from pathlib import Path
import argparse
import gzip
import json
import re
import return273_runs as d
from bin212_report import disk
from place266_report import inventory,brick,check,nbt
from visit255_report import write


def backpack(file):
    data=file.read_bytes()
    tree=nbt.compound(gzip.decompress(data))
    return inventory(data),tree[b"Inventory"]


def report(root,out,first=d.EXP.parent/"270",second=d.EXP.parent/"272",*,runner=d,refs=None):
    path=root/"runs"
    m=json.loads((path/"manifest.json").read_text(encoding="utf8"))
    check(sources_match(m["sources"],runner.sources()) and set(m["clients"])==set(m["worlds"])==set(runner.JOBS),"inputs")
    files={p.name:d.lab.digest(p) for p in path.iterdir() if p.name!="manifest.json"}
    check(m["files"]==files,"file hashes")
    tables=defaultdict(list)
    for key,(n,j) in runner.JOBS.items():
        ref=(refs or {270:first,272:second})[n]/"runs"
        snapshot=m["worlds"][key]
        source=json.loads((ref/"manifest.json").read_text(encoding="utf8"))
        check("level.dat" in snapshot and snapshot["data/command_storage_chronon.dat"]==d.lab.digest(ref/f"{j}.dat")
              and "region/r.0.0.mca" in snapshot and all(f"region/r.{i}.0.mca" in snapshot for i in range(1,8)),
              "missing stopped world")
        check(source["java"]==m["java"] and source["clients"][j]==m["clients"][key],"different runtime")
        for item,h in source["server"].items():
            if item.startswith(("lib/","mods/")):check(m["server"][item]==h,"different jar")
        text=(path/f"{key}.txt").read_text(encoding="ascii")
        check(re.findall(r"LIVE module=(\w+) provider=",text)==d.q.ORDER and
              text.count("LIVE tickHook=1")==1 and "All dimensions are saved" in text,"stop")
        for label in ("ready","reply"):
            check("LIVE "+label+" ports=1024 in=20480,20480,40960 out=20480,20480" in text,"ledger sync")
        for who in d.NAMES:
            receipt=(path/f"{key}-{who}.txt").read_text(encoding="ascii").splitlines()
            check(receipt==["Setting user: "+who,"Connecting to 127.0.0.1, "+str(m["port"]),"Stopping!"],
                  "client receipt")
            check(text.index(who+" joined the game")<text.index("[Server] RETURN_1_")<
                  text.index("[Server] RETURN_7_")<text.index(who+" left the game"),"user session")
        old=disk(ref,j,"GQ")
        new=disk(path,key,"GQ")
        tables["stock"].append(new)
        check(new["physical"]==old["physical"]==40960 and old["native"]==new["native"]==0,"ownership")
        check(nbt.compound(gzip.decompress((ref/f"{j}.dat").read_bytes()))==
              nbt.compound(gzip.decompress((path/f"{key}.dat").read_bytes())),"ledger changed")
        left=0
        names=sorted(f for f in snapshot if f.startswith("playerdata/") and f.endswith(".dat"))
        check(len(names)==2,"two users")
        for i,name in enumerate(names):
            before=ref/f"{j}-player{i}.bin"
            check(snapshot[name]==d.lab.digest(before),"old player")
            after=path/f"{key}-player{i}.bin"
            state=backpack(before)
            check(state==backpack(after),"player inventory changed")
            left+=state[0]
        built=0
        for i in range(1,8):
            field=f"-site{i}.bin"
            a,b=[brick((p/(u+field)).read_bytes()) for p,u in ((ref,j),(path,key))]
            live=re.findall(r"\[Server\] RETURN_"+str(i)+r"_(stone_bricks|air)",text)
            check(a==b and live==["stone_bricks" if a else "air"],"cold brick")
            check(f"Teleported ChrononTwo to {512*i+10}.500000, -60.000000, 3.500000" in text,"visit")
            tables["site"].append(dict(job=key,x=32*i,before=a,live=live[0],after=b))
            built+=a
        check(built+left==7,"lost or duplicated")
        tables["restart"].append(dict(job=key,source=n,trial=j,users=2,sites=7,built=built,left=left,
                                      physical=new["physical"],native=new["native"]))
    write(tables,out)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--first",type=Path,default=d.EXP.parent/"270")
    p.add_argument("--second",type=Path,default=d.EXP.parent/"272")
    args=p.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    report(args.root,args.output,args.first,args.second)
