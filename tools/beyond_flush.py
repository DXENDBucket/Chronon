"""Rebuild 313–317 from archived records, including disabled probes and one-tick controls."""
import json
import tempfile
from collections import Counter
from pathlib import Path

from beyond_objects import ROOT,verify
from beyond_feedback import signal,guards
from beyond_dispatch import rows,total
from visit255_report import check
import return315_runs
import walk317_runs
import flush314_runs
import rush316_runs
import flush_view

REPORTS=("phase313","flush314","return315","rush316","walk317")


def old():
    for s,inside,before,after,slow in (("310",410,165,111,116),("311",288,127,53,84)):
        part=[r for r in rows(313,"alignment") if r["series"]==s and r["wire"]!=""]
        check(Counter(r["phase"] for r in part)==dict(inside=inside,before=before,after=after),"historical timing")
        check(sum(int(r["wire"])>40000000 for r in part)==slow and
              all(r["phase"]=="before" for r in part if int(r["wire"])>40000000),"historical tails")
        print(s,"regular, before, after, slow",inside,before,after,slow)
    path={(r["job"],r["step"]):r for r in rows(310,"path")}
    saved=[a for a in rows(310,"action") if a["saved"]=="1"]
    missed=sum(int(path[a["job"],a["step"]]["sim"])<0 for a in saved)
    check((missed,len(saved))==(39,114),"tickChunk counterexample")
    print("310 placed without tickChunk in residence",missed,len(saved))


def live(n,runner):
    jobs=runner.JOBS
    options={} if n==314 else dict(extra=rows(n,"rush"),supply=28)
    signal(n,len(jobs),**options)
    detail=rows(n,"pipeline")
    line=rows(n,"alignment")
    sizes=Counter(r["job"] for r in line)
    check(len(line)==len(rows(n,"frame")) and set(sizes)==set(jobs),"stream count")
    check(Counter(r["job"] for r in detail)=={j:sizes[j] for j in jobs if flush314_runs.detailed(j)},"probe coverage")
    check(len(rows(n,"fixed"))==4*len(jobs) and len(rows(n,"machine"))==2*len(jobs),"time and CPU")
    check(all(r["series"]==str(n) and int(r["changed"])==int(r["phase"]=="before" and runner.early(r["job"]))
              and r["actual"]==str(int(r["original"])+int(r["changed"])) for r in line),"changed another batch")
    check(all(int(r["to_flush"])==sum(int(r[k]) for k in ("prepare","dispatch","encode","wait")) and
              int(r["wire"])==int(r["to_flush"])+int(r["residual"]) for r in detail),"pipeline accounting")
    for arm in (0,1):
        fast=[r for r in detail if int(r["arm"])==arm and r["phase"]=="before"]
        check(fast,"no exposure")
        print(n,arm,"before, >40ms buffer, >40ms handler, older prefix",len(fast),
            sum(int(r["wait"])>40000000 for r in fast),sum(int(r["wire"])>40000000 for r in fast),
            sum(int(r["older"])>0 for r in fast))
    if n==314:
        ring=rows(n,"ring")
        check(sum(int(a["overwritten"]) for a in ring)==50 and
              sum(int(a["extra_unknown"])>0 for a in ring)==41,"slot expiry")
    if n==316:
        overlaps=rows(n,"obstruction")
        check(len(overlaps)==total(rows(n,"challenge"),"on_server")==23,"early arrivals")
        check(all(int(a["use_entry"])<int(a["exit"])<=int(a["ack_main"])<=int(a["use_main"]) and
                  int(a["required"])==int(a["position"])+1 and
                  int(a["cover"])==max(0,int(a["lead"])+int(a["unload"])-int(a["span"])) and
                  a["generation"]==a["refused"]==a["attempts"] and a["unloaded"]=="0"
                  for a in overlaps),"first-use obstruction")
        print(n,"lead, overlap lower bound, failures",*(total(overlaps,k) for k in ("lead","cover","refused")))
        for arm in (0,1):
            a=[r for r in rows(n,"challenge") if r["arm"]==str(arm)]
            check(len(a)==42 and all(int(r["completed"])+int(r["late"])==int(r["saved"]) and
                 (r["completed"]!="1" or 0<=int(r["posted"])<=int(r["packet"])<=int(r["use"])<int(r["exit"]))
                 for r in a),"one-tick result")
            print(n,arm,"single tick",Counter(r["status"] for r in a),
                  *(total(a,k) for k in ("timely","joint","completed","late")))


def cold(n,runner,supply):
    opened=rows(n,"restart")
    check({r["job"]:r["trial"] for r in opened}==runner.JOBS and len(opened)==len(runner.JOBS),"cold trials")
    for r in opened:
        b,=[a for a in rows(n-1,"bricks") if a["job"]==r["trial"]]
        check((b["built"],b["left"])==(r["built"],r["left"]) and
              int(r["after"])+int(r["left"])==supply+1 and r["crossed"]=="2","cold use")
    check(total(rows(n,"stock"),"physical")==len(opened)*40960 and len(rows(n,"site"))==len(opened)*7,"factory")
    guards(n,len(opened)*2)
    print(n,"placed, left, placed after",*(total(opened,k) for k in ("built","left","after")))


def audit():
    old()
    def meta(n):return json.loads((ROOT/f"experiments/{n}/runs/manifest.json").read_bytes())
    check(meta(314)["snapshot"]==meta(316)["snapshot"]==meta(310)["snapshot"],"different baseline")
    live(314,flush314_runs)
    cold(315,return315_runs,14)
    live(316,rush316_runs)
    cold(317,walk317_runs,28)
    check(flush_view.render()==flush_view.DEST.read_bytes(),"stale viewer")


if __name__=="__main__":
    base=ROOT/".local"
    base.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=base) as tmp:verify(Path(tmp),REPORTS,313,{})
    audit()
