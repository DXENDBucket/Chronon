"""Offline replay of the Beyond Retry data, including probe controls, saved effects and timeline."""
from pathlib import Path
import json,tempfile
from beyond_objects import ROOT,verify
from beyond_dispatch import rows,total
from beyond_feedback import guards
from visit255_report import check
from retry_view import check_page

def manifest(n):
    return json.loads((ROOT/f"experiments/{n}/runs/manifest.json").read_bytes())

def archive(n,count):
    meta=manifest(n)
    guards(n,2*count)
    stock=[x for x in rows(n,"stock") if x["job"]!="seedGI"]
    check(len(stock)==count and all(e["paid"]==e["physical"]=="40960" and e["native"]=="0" and
          e["routes"]=="1024" for e in stock),"items")
    if n==324:return
    ref=manifest(319)
    check(all(ref[k]==meta[k] for k in ("os","cpu","java","flags","rebuilt_seed_sha256","snapshot")),
          "not the same factory")
    blocks=rows(n,"bricks")
    check(len(blocks)==count and all(int(r["built"])+int(r["left"])==28 for r in blocks),"bricks")
    normal=rows(n,"action")
    rush=rows(n,"rush")
    check(len(normal)==len(rush)==14*count and total(normal,"saved")==total(blocks,"built")
          and all(r["saved"]=="0" and r["status"] in ("missing","reach") for r in rush),"construction")
    misses=[(r["job"],r["visit"],r["status"]) for r in normal if r["saved"]=="0"]
    check(misses==([] if n==322 else [("1BM","1","awaiting")]),"first use")
    absent={(r["job"],r["visit"]) for r in rush if r["status"]=="missing"}
    check(absent==(set() if n==322 else {(j,v) for j in ("0BM","1BM") for v in ("142","206")}),"rush input")
    if n==323:
        first,=[r for r in rows(n,"order") if r["job"]=="1BM" and r["visit"]=="1"]
        check(first["current"]=="4" and first["required"]=="5" and int(first["main_delta"])>0
              and int(first["client_delta"])>0 and int(first["post_delta"])>0,"position correction")
    check(len(rows(n,"fixed"))==4*count,"wall samples")
    for job in meta["jobs"]:
        check((f"{job}-life236.csv.gz" in meta["files"])==(n==322),"probe state")
    outputs=[r for r in rows(n,"outcome") if r["group"]=="ordinary"]
    check(len(outputs)==2 and all(int(o["n"])==768*count//2 and int(o["built32"])==7*count-int(n==323 and o["arm"]=="1")
        and int(o["trace"])==(n==322) and int(o["visits32"])==217*count//2 for o in outputs),"pair")
    check(all(r["flush"]=="1" and int(r["arm"])==int(r["job"][0])%2 for r in rows(n,"attempt")),
          "flush or arm")
    print(n,"arm, first, built32, sent, actual unload, retries, backlog")
    for o in outputs:print(*(o[k] for k in ("arm","first","built32","sent","unloading","failures","backlog")))

def audit():
    old=rows(321,"episodes")
    check(len(old)==14 and total(old,"no_poll")==13,"old episodes")
    step={(r["job"],r["tick"]):r for r in rows(321,"transition")}
    for job,revived,left in (("2BM","16","14"),("3BM","32","28")):
        a=step[job,"555"]
        b=step[job,"559"]
        check(a["left"]==b["left"]=="200" and a["refused"]==a["revived"]=="0" and
              b["revived"]==revived and b["open"]==left and int(b["refused"])>0,"old split")
    for n,c in ((322,2),(323,6),(324,2)):archive(n,c)
    a,b=manifest(322),manifest(323)
    check(a["server"].keys()==b["server"].keys() and
          all(a["server"][k]==b["server"][k] for k in a["server"] if k!="counter.dll"),"runtime")
    onset=[e for e in rows(323,"episodes") if int(e["start"])<=768<=int(e["end"])]
    passes={(r["job"],r["tick"]):r for r in rows(323,"passes") if int(r["tick"])<769}
    check(len(onset)==len({e["job"] for e in onset})==6,"each crossed the end of the drive")
    for case in onset:
        v=passes[case["job"],case["previous"]]
        check(v["queued"]==v["issued"]=="200" and v["scan"]==v["gate"]==v["polls"]=="0"
              and int(case["revived"])>0,"actual gates")
    compare={e["group"]:e for e in rows(323,"outcome") if e["group"]!="ordinary"}
    for n in (0,2,4):
        original,candidate=[compare[str(k)+"BM"] for k in (n,n+1)]
        check(original["tail_done"]==candidate["tail_done"]=="0" and
              int(original["tail_alloc"])>int(candidate["tail_alloc"]) and
              int(original["tail_ns"])<int(candidate["tail_ns"]),"pair not replicated")
    check(float(compare["1BM"]["mean_ms"])>float(compare["0BM"]["mean_ms"]),"adverse pair")
    waits=rows(322,"fullwait")
    check(len(waits)==580 and len([e for e in waits if e["compatible"]=="0"])==42 and
          all(sum(int(e[k]) for k in ("queue","executor","body","other","resume"))==int(e["span"]) and
          (e["compatible"]=="1" or int(e["callback_minus_return"])<0 and int(e["queue"])==0)
              for e in waits),"matching boundaries")
    long=rows(322,"long")
    check(len(long)==17 and all(int(e["until_wrap_ns"])/int(e["wait_ns"])>.9958
           and 0<=int(e["cancel"])<int(e["wrapped"]) for e in long),"long waits")
    check(len(rows(322,"references"))==10941 and len(rows(322,"generations"))==257,"references")
    for x in rows(322,"exposure"):
        tail=[r for r in rows(322,"production") if r["job"]==x["job"] and 641<=int(r["step"])<=768]
        check(len(tail)==128 and all(t["before"]==x["pending"] and t["posted"]==t["wrapped"]==t["finished"]=="0"
              for t in tail) and x["waiting"]==x["attempts"]==x["cancelled"]==x["before_wrap"],
              "tail not covered")
    pair={x["job"]:x for x in rows(323,"bricks")}
    check(len(rows(324,"restart"))==2 and all(x["crossed"]=="2" and
          x["built"]==pair[x["trial"]]["built"] and x["left"]==pair[x["trial"]]["left"] and
          int(x["after"])==int(x["built"])+1 for x in rows(324,"restart")),"restart")
    clicks=rows(324,"click")
    check(len(clicks)==2 and all(x["add_phase"]==x["handler_phase"]=="wait" and
          0<=int(x["delivery"])<int(x["waitEnd"]) for x in clicks),"ordinary service")
    first,=[x for x in rows(324,"site") if x["job"]=="A1" and x["x"]=="32"]
    check(first["before"]==first["after"]=="2","rejected use must remain absent")
    check_page()
    print("14 aligned timelines, 20 protected clients, both resumed worlds checked")

if __name__=="__main__":
    (ROOT/".local").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT/".local") as folder:
        verify(Path(folder),("fork321","lease322","fifo323","walk324"),321,{})
    audit()
