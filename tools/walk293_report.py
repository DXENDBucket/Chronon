"""Join the two saved sites, ordered server markers, slow client path and the extra block."""
from collections import defaultdict
from pathlib import Path
import gzip
import json
import re
import walk293_runs as d
from layer276_report import guard
from revision290_report import mask,rows
from return273_report import disk,nbt,backpack
from visit255_report import write,check,cli


def path_check(points):
    phases=[int(v["phase"]) for v in points]
    # The server can see the hitbox in the target box before the centre reaches 17.5.
    # In that case the same input sample makes both 1 -> 2 and 2 -> 3 transitions.
    check(phases==sorted(phases) and set(phases) in ({1,2,3,4,5},{1,3,4,5}) and
          phases.count(5)==1,"movement sequence")
    z=[float(v["z"]) for v in points]
    check(abs(z[0]-3.5)<.1 and 17.5<=max(z)<19 and 5.8<z[-1]<7.1,"endpoints")
    check(z[phases.index(3)]>=17.5 and z[phases.index(4)]<=6.8 and
          all((v<17.5 if p==1 else v>=17.5 if p==2 else v>6.8 if p==3 else v<=6.8)
              for p,v in zip(phases,z)),"movement thresholds")
    for i,v in enumerate(points):
        check(abs(float(v["x"])-3594.5)<.05 and int(v["tick"])==i+1 and
              int(v["input"])=={1:1,3:-1}.get(phases[i],0),"trajectory")
        check((int(v["use"]) in (0,2) if phases[i]==5 else int(v["use"])==-1),"one use")
    changes=[b-a for a,b in zip(z,z[1:])]
    cross=sum((a<16)!=(b<16) for a,b in zip(z,z[1:]))
    check(cross==2 and max(map(abs,changes))<.35 and phases.count(4)>=12,"no position jump")
    return dict(points=len(z),forward=phases.count(1),reverse=phases.count(3),furthest=max(z),
        end_z=z[-1],distance=sum(map(abs,changes)),peak=max(map(abs,changes)),crossed=cross)


def verify(root,out,ref,*,slots=(3,4),supply=14):
    path=root/"runs"
    prev=ref/"runs"
    m=json.loads((path/"manifest.json").read_text(encoding="utf8"))
    source=json.loads((prev/"manifest.json").read_text(encoding="utf8"))
    check(m["sources"]==d.sources() and m["java"]==source["java"] and
          set(m["clients"])==set(m["worlds"])==set(d.JOBS),"inputs")
    check({p.name:d.lab.digest(p) for p in path.iterdir() if p.name!="manifest.json"}==m["files"],"archives")
    for name,h in source["server"].items():
        if name.startswith(("lib/","mods/")):check(h==m["server"][name],"runtime")
    tables=defaultdict(list)
    for key,j in d.JOBS.items():
        snapshot=m["worlds"][key]
        check(m["clients"][key]==source["clients"][j] and "level.dat" in snapshot and
              all(f"region/r.{k}.0.mca" in snapshot for k in range(8)),"world")
        log=(path/f"{key}.txt").read_text(encoding="ascii")
        check(re.findall(r"LIVE module=(\w+) provider=",log)==d.q.ORDER and
              log.count("LIVE tickHook=1")==1 and "All dimensions are saved" in log,"server")
        for label in ("ready","reply"):
            check("LIVE "+label+" ports=1024 in=20480,20480,40960 out=20480,20480" in log,"ledger")
        markers=re.findall(r"\[Server\] (RETURN_\d+_\d+|WALK_\w+)",log)
        expected=[]
        check(log.count("Teleported ChrononTwo")==7 and log.count("Replaced a slot on ChrononTwo")==1,"administration")
        for who in d.NAMES:
            receipt=(path/f"{key}-{who}.txt").read_text(encoding="ascii").splitlines()
            check(receipt==["Setting user: "+who,"Connecting to 127.0.0.1, "+str(m["port"]),"Stopping!"],"client")
            check(log.index(who+" joined the game")<log.index("RETURN_1_")<log.index("WALK_BUILT")
                  <log.index(who+" left the game"),"session")
            tables["guard"].append(guard(path,key,who))
        old=disk(prev,j,"GQ")
        new=disk(path,key,"GQ")
        check(new["physical"]==old["physical"]==40960 and old["native"]==new["native"]==0,"stock")
        tables["stock"].append(new)
        check(snapshot["data/command_storage_chronon.dat"]==d.lab.digest(prev/f"{j}.dat") and
              nbt.compound(gzip.decompress((prev/f"{j}.dat").read_bytes()))==
              nbt.compound(gzip.decompress((path/f"{key}.dat").read_bytes())),"ledger changed")
        profiles=sorted(f for f in snapshot if f.startswith("playerdata/") and f.endswith(".dat"))
        check(len(profiles)==2,"profiles")
        left=0
        for i,name in enumerate(profiles):
            file=prev/f"{j}-player{i}.bin"
            before=backpack(file)
            check(snapshot[name]==d.lab.digest(file) and before==backpack(path/f"{key}-player{i}.bin"),
                  "original inventory or survival changed")
            left+=before[0]
        built=0
        for i in range(1,8):
            a=mask((prev/f"{j}-site{i}.bin").read_bytes(),slots)
            b=mask((path/f"{key}-site{i}.bin").read_bytes(),(*slots,6))
            check(b==(a|(8 if i==7 else 0)) and
                  f"Teleported ChrononTwo to {512*i+10}.500000, -60.000000, 3.500000" in log,"site")
            expected.append(f"RETURN_{i}_{a}")
            built+=a.bit_count()
            tables["site"].append(dict(job=key,x=32*i,before=a,after=b))
        check(expected+["WALK_OVER","WALK_BACK","WALK_BUILT"]==markers and built+left==supply,"effects")
        trajectory=path_check(rows(path/f"{key}-path.csv"))
        tables["restart"].append(dict(job=key,trial=j,built=built,left=left,after=built+1,**trajectory))
    write(tables,out)


if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("--ref",type=Path,default=d.EXP.parent/"292")
    args=p.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    verify(args.root,args.output,args.ref)
