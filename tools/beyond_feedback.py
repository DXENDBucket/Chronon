"""Recompute the feedback experiments using only archived inputs, no Java processes."""
from pathlib import Path
import json
import tempfile

from beyond_objects import ROOT,verify
from beyond_dispatch import rows,total,worlds
from visit255_report import check
from revisit312_runs import JOBS

REPORTS=("prefix309","progress310","marker311","revisit312")


def history():
    detail=[r for r in rows(310,"batch") if r["series"]=="307"]
    old=rows(307,"echo")
    for j,first,last in (("5BM",425,470),("9BM",641,768)):
        spans=[[int(a["ns"]) for a in old if a["job"]==j and first<=int(a["step"])<=last
                and a["player"]==player] for player in ("home","away")]
        check(len(spans[0])==len(spans[1]) and max(spans[0])<35000000<2000000000<max(spans[1]),"peer")
        print("307",j,"peer and traveller echo range",[(min(r),max(r)) for r in spans])
    for job,step,regular,extra,early in (("5BM",470,2,11,12),("9BM",768,27,0,27)):
        p,=[a for a in rows(309,"prior") if a["job"]==job and int(a["step"])==step and a["extra"]=="0"]
        wall=int(p["epoch"])
        pending=[r for r in detail if r["job"]==job and int(r["sent"])<wall<int(r["application"])-5000000]
        replies=sum(int(r["receipt"])<wall-5000000 for r in pending)
        check((len(pending),total(pending,"extra"),replies)==(regular+extra,extra,early),"batch counterexample")
        check((int(p["regular"]),int(p["resumed"]))==(regular,extra),"centre attribution")
        print("307",job,"regular, extra, already acknowledged",regular,extra,replies)


def guards(n,count):
    a=rows(n,"guard")
    check(len(a)==count and len({(r["job"],r["client"]) for r in a})==count and
          all(int(r["grab"])>0 for r in a),"mouse isolation")
    print(n,"protected clients, intercepted grabs, warps",count,total(a,"grab"),total(a,"warp"))


def signal(n,jobs,**options):
    worlds(n,jobs,**options)
    guards(n,jobs*2)
    remote=rows(n,"acknowledged")
    check(len(remote)==jobs and all(r["confirmed"]==r["centres"] for r in remote),"ending prefix")
    fast=rows(n,"progress")
    check(total(remote,"centres")==len(rows(n,"frame")),"frame count")
    check(len(fast)==jobs*640+len(rows(n,"single")) and all(int(r["low"])<=int(r["raw"])<=int(r["remote"])
          for r in fast),"service coverage")
    for r in rows(n,"single"):
        check(int(r["start"])<=int(r["take"])<=int(r["send"])<=int(r["end"]),"batch")
    check(all(r["invisible"]==r["owner"]==r["same"]=="1" for r in rows(n,"publication")),"publication")
    check(all(r["result"] in ("take","forget") for r in rows(n,"lifetime")),"delivery drain")
    print(n,"position replies, game accepted, opportunities",total(remote,"received"),total(remote,"effective"),len(fast))
    for key in ("unacked","valid","raw","best","marker"):
        part=[r for r in rows(n,"quality") if r["source"]==key and r["stage"]=="all"]
        if not part:continue
        check(len(part)==jobs,"job coverage")
        print(key,"busy, misses, clear, alarms, stale",*(total(part,k) for k in ("busy","miss","clear","false","stale")))


def audit():
    history()
    signal(310,10)
    signal(311,4)
    def meta(n):return json.loads((ROOT/f"experiments/{n}/runs/manifest.json").read_bytes())
    check(meta(310)["snapshot"]==meta(311)["snapshot"]==meta(307)["snapshot"],"factory snapshot")
    paired=rows(311,"pairedSignal")
    check(len(paired)==len(rows(311,"progress")) and all(
        int(r["low"])<=int(r["marker"])<=int(r["raw"]) for r in paired),"marker coverage")
    check(len(rows(311,"machine"))==8,"resource sample")
    opened=rows(312,"restart")
    check({r["job"]:r["trial"] for r in opened}==JOBS and len(opened)==4,"world identity")
    for r in opened:
        b,=[a for a in rows(311,"bricks") if a["job"]==r["trial"]]
        check((b["built"],b["left"])==(r["built"],r["left"]) and
              int(r["after"])+int(r["left"])==15 and r["crossed"]=="2","reopen")
    check(total(rows(312,"stock"),"physical")==4*40960 and len(rows(312,"site"))==28 and
          len(rows(312,"pacing"))==8,"cold coverage")
    guards(312,8)
    import feedback_view
    check(feedback_view.render()==feedback_view.DEST.read_bytes(),"stale viewer")
    print("312 built, left, now built",*(total(opened,k) for k in ("built","left","after")))


if __name__=="__main__":
    base=ROOT/".local"
    base.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=base) as tmp:verify(Path(tmp),REPORTS,309,{})
    audit()
