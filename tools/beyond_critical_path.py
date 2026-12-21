"""Rebuild 300–305 from archived data. No network, game launch or native compilation."""
import json
import tempfile
from pathlib import Path

from beyond_objects import ROOT,verify
from beyond_dispatch import worlds,published,rows,total
from visit255_report import check
from path_view import render,DEST
from walking305_runs import JOBS

REPORTS=("span300","turn301","queue302","cell303","bypass304","walking305")


def causal():
    old=rows(300,"span")
    check(len(old)==140 and all(int(a["home"])>=int(a["got"]) and a["ring"]=="9"
                                for a in old if a["cycle"]=="1"),"peer or neighbour")
    for n,count in ((301,2),(302,1)):
        blocks=rows(n,"blocking")
        check(len(blocks)==count*7,"missing site")
        turns=rows(n,"handoff")
        for b in blocks:
            spans=[r for r in turns if r["job"]==b["job"] and r["site"]==b["site"]]
            critical=sum(int(b[k]) for k in ("prior","direct"))
            check(critical+int(b["other"])==int(b["get_ns"]),"critical path")
            check(sum(total(spans,k) for k in ("permit","schedule","inside","storage","wake"))
                  <=critical,"double counted")
        print(n,"sync, before dispatch, scheduled",total(blocks,"get_ns"),total(turns,"permit"),total(turns,"schedule"))
    writes=[a for a in rows(302,"prior") if a["kind"]=="5"]
    check(total(writes,"n")==3297 and all(a["n"]==a["different"] and
          a["other_region"]==a["after_submit"] for a in writes),"cross-region")
    print("302 overlap after submission",total(writes,"other_region"))


def recovery():
    before=rows(304,"bricks")
    again=rows(305,"restart")
    check(len(again)==4 and {r["job"]:r["trial"] for r in again}==JOBS,"wrong worlds")
    for a in again:
        b,=[v for v in before if a["trial"]==v["job"]]
        check((a["built"],a["left"])==(b["built"],b["left"]) and
              int(a["after"])+int(a["left"])==15 and a["crossed"]=="2","changed inventory")
    print(305,"built, preserved, now built",total(again,"built"),total(again,"left"),total(again,"after"))


def repeated():
    from bypass304_runs import EXP,lab,sources
    from bin212_report import disk
    from layer276_report import guard
    from revision290_report import mask,inventory,v,rows as read_csv
    path=EXP/"repeat/runs"
    j="8BM"
    meta=json.loads((path/"manifest.json").read_text())
    files={f.name:lab.digest(f) for f in path.iterdir() if f.name!="manifest.json"}
    check(files==meta["files"] and meta["sources"]==sources(),"repeat inputs")
    checks=[guard(path,j,who) for who in ("ChrononTest","ChrononTwo")]
    events=v.parse(path/(j+"-visit.csv.gz"))
    orders=[a for a in events if a["event"]=="order"]
    left=orders[2]["ns"]
    right=orders[3]["ns"]
    check((orders[2]["x"],orders[3]["x"])==(96,128),"wrong residence")
    focus=[e for e in events if left<e["ns"]<right and e["x"]==96]
    chain=[(e["event"],e["step"]) for e in focus if e["event"] in ("send","packet","placed")]
    check(chain==[("send",163),("packet",172),("placed",172),("send",175),
                  ("packet",176),("placed",176)],"repeated centre")
    clicks=read_csv(path/(j+"-actions.csv"))
    check([(r["x"],r["z"]) for r in clicks[2:4]]==[("96","3"),("96","4")],"early build")
    views=read_csv(path/(j+"-view.csv"))
    check([r["mask"] for r in views if r["x"]=="96"][:2]==["0","1"],"first edit unseen")
    stock=disk(path,j,"GQ")
    check(stock["physical"]==40960 and stock["native"]==0,"repeat stock")
    blocks=sum(mask((path/f"{j}-site{i}.bin").read_bytes()).bit_count() for i in range(1,8))
    left=sum(inventory((path/f"{j}-player{i}.bin").read_bytes()) for i in range(2))
    check(blocks==sum(e["event"]=="placed" for e in events)==14-left,"repeat conservation")
    print("304 unpaired repeated centre",blocks,left,"protected",len(checks),
          "blocked grabs/warps",total(checks,"grab"),total(checks,"warp"))


def cross_check():
    repeated()
    causal()
    for n,count in ((301,2),(302,1),(304,9)):
        worlds(n,count)
        published(n)
        check(all(a["extra"]=="0" for a in rows(n,"pass")),"dispatch shortcut")
    full,served=rows(303,"summary")
    check(full["possible"]==served["served"]=="65627" and full["served"]=="0","component")
    remote=rows(304,"remote")
    check({r["job"] for r in remote}=={"6BM","1BM","3BM","5BM","9BM"} and
          all(r["total"]=="14336" for r in remote),"remote scans")
    first=rows(304,"first")
    check(len(first)==126 and all((int(a["use"])>=0)==(a["saved"]=="1") for a in first),"use")
    recovery()
    for n,clients in ((301,4),(302,2),(304,18),(305,8)):
        data=rows(n,"guard")
        check(len(data)==clients==len({(r["job"],r["client"]) for r in data}) and
              all(int(r["grab"])>0 for r in data),"pointer")
        print(n,clients,"protected, blocked grabs/warps",total(data,"grab"),total(data,"warp"))
    check(render(ROOT/"experiments").encode()==DEST.read_bytes(),"stale chart")


if __name__=="__main__":
    base=ROOT/".local"
    base.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=base) as temp:verify(Path(temp),REPORTS,300,{})
    cross_check()
