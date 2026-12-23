"""Offline reconstruction of all Beyond Service tables, timing cases, client guards and cold saves."""
from collections import Counter
from statistics import median
import json,tempfile
from pathlib import Path
from beyond_objects import ROOT,verify
from beyond_dispatch import rows,total
from beyond_feedback import guards
from visit255_report import check
from service_view import PAGE,render

def meta(n):
    return json.loads((ROOT/f"experiments/{n}/runs/manifest.json").read_bytes())

def facts(n,count,trace):
    m=meta(n)
    guards(n,2*count)
    stock=[e for e in rows(n,"stock") if e["job"]!="seedGI"]
    check(len(stock)==count and all(e["native"]=="0" and e["routes"]=="1024" and
          e["physical"]==e["paid"]=="40960" for e in stock),"stock")
    if n==330:return
    ref=meta(319)
    check(all(m[k]==ref[k] for k in ("snapshot","java","os","cpu","flags","rebuilt_seed_sha256")),"factory")
    for j in m["jobs"]:
        check((f"{j}-watch328.csv.gz" in m["files"])==trace and f"{j}-bridge328.csv.gz" in m["files"] and
              all(f"{j}-{s}.csv.gz" not in m["files"] for s in ("life236","dispatch","reply325")),"trace")
    check(len(m["jobs"])==len(rows(n,"arms328"))==count and len(rows(n,"fixed"))==count*4,"drives")
    uses=rows(n,"attempt")
    check(len(uses)==28*count and all(r["flush"]=="1" and int(r["arm"])==int(r["job"][0])%2 for r in uses),"variant")
    bricks=rows(n,"bricks")
    check(len(bricks)==count and all(int(b["built"])+int(b["left"])==28 and
          total([u for u in uses if u["job"]==b["job"]],"saved")==int(b["built"]) for b in bricks),"builds")
    results=[r for r in rows(n,"outcome") if r["group"]=="ordinary"]
    check(len(results)==2 and all(int(r["n"])==768*count//2 and int(r["trace"])==trace and
          int(r["visits32"])==217*count//2 for r in results),"windows")
    print(n,"arm, first, built32, sent, unloaded, tail failures, recovery")
    for r in results:print(*(r[k] for k in ("arm","first","built32","sent","unloading","last128","recover_unloads")))

def history():
    for n,work,turns,span,old in ((325,"2542",[850,851],49733300,479400),
                                 ("325/wide","16671",[1174,1175],49969100,658300)):
        events=[r for r in rows(n,"choices") if r["work"]==work and r["phase"] in ("last","won")]
        check([int(x["tick"]) for x in events]==turns and all(x["want"]==x["rank"]=="45" for x in events)
              and int(events[-1]["first_run"])-int(events[-1]["offer"])==span,"last choice")
        period,=[x for x in rows(n,"period325") if x["job"]=="0BM" and x["tick"]=="641" and x["ch"]=="1"]
        check(period["items"]==period["batches"]=="19" and period["pending"]=="0"
              and period["full"]=="9" and int(period["offered"])==old,"old short groups")

def timing():
    lanes=rows(328,"lanes328")
    check(total(lanes,"items")==136577 and total([x for x in lanes if x["nested"]=="1"],"items")==552,"items")
    phases=rows(328,"phases328")
    allrows=[x for x in phases if x["label"]=="all"]
    cases=[x for x in phases if x["label"]=="long"]
    check(total(allrows,"batches")==132304 and total(allrows,"races")==151,"first tasks")
    data=rows(328,"samples328")
    long=[x for x in data if int(x["delay"])>=10000000]
    split=[x for x in long if int(x["split"])]
    check(len(data)==len({(r["job"],r["batch"]) for r in data})==1670 and
          len(long)==total(cases,"batches")==762 and len(split)==692 and
          sum(int(r["switched"])<int(r["pick"]) for r in split)==644,"cutover")
    check(total(data,"split")==total(allrows,"split")==793 and total(long,"cross")==545 and
          total(data,"cross")==total(allrows,"cross")==690 and total(long,"prior")==46,"exceptions")
    for key in ("lower","upper","delay","scan","failed","unloaded","partial","cross","flip","split","late"):
        check(total(long,key)==total(cases,key),key)
    check(total(long,"lower")==35155087800 and total(long,"delay")==35157111600 and
          total(long,"scan")==33013794000 and total(long,"late")==0 and
          all(int(x["lower"])*10000>=9994*int(x["delay"]) for x in long),"shares")
    for e in data:
        intervals=[tuple(map(int,r.split("/"))) for r in e["spans"].split()]
        check(sum(min(b,int(e["head"]))-max(a,int(e["added"])) for _,a,b in intervals)==int(e["scan"]),"overlap")
    actual={int(r["batch"]):r for r in data if r["job"]=="0BM"}
    for batch,delay,scan,cross,switched in [(12851,34200,0,0,0),(12852,58904300,49117700,1,1),
                                            (1796,2103500,336500,1,1),(11391,14513400,11885100,1,0)]:
        check([int(actual[batch][k]) for k in ("delay","scan","cross","split")]==[delay,scan,cross,switched],"sample")
    check(actual[12852]["failed"]=="536254" and actual[11391]["unloaded"]=="289","different outcomes")
    by={(e["job"],int(e["batch"])):e for e in data}
    def compare(group):
        pairs=[(by[(x["job"],int(x["batch"])-1)],x) for x in group]
        check(all(a["ch"]==b["ch"] and int(a["all"])<int(b["switched"]) for a,b in pairs),"prior feedback")
        return (sum(int(a["all"])<int(b["previous"]) for a,b in pairs),
                sum(a["n"]=="1" for a,b in pairs),median(int(b["pick"])-int(a["all"]) for a,b in pairs))
    check(compare(split)==(691,231,17800) and
          compare([e for e in data if int(e["split"]) and int(e["delay"])<10000000])==(101,99,7300),"turns")
    check(PAGE.read_text(encoding="utf8")==render(),"timeline")
    print("132304 batches, 762 long waits, 692 deadline switches, 101 shorter counterexamples")

def audit():
    history()
    facts(328,2,True)
    timing()
    facts(329,6,False)
    pairs={e["group"]:e for e in rows(329,"outcome")}
    arms=rows(329,"arms328")
    check(total(arms,"ordinary")==179151 and total(arms,"fast")==170590,"direct requests")
    for i in (0,2,4):
        a,b=(pairs[f"{n}BM"] for n in (i,i+1))
        check(float(a["p99_ms"])<float(b["p99_ms"]) and
              (float(a["mean_ms"])>float(b["mean_ms"]))==(i==0),"pair direction")
    check({j for j,r in pairs.items() if j!="ordinary" and int(r["tail_done"])}=={"4BM"},"tail")
    miss,=[r for r in rows(329,"attempt") if r["status"]=="awaiting"]
    check(miss["job"]=="2BM" and miss["visit"]=="15" and int(miss["current"])+1==int(miss["required"])
          and miss["saved"]=="0" and miss["serial_gap"]=="50821900","position")
    op,=[r for r in rows(329,"action") if r["status"]=="awaiting"]
    check(op["job"]==miss["job"] and op["visit"]==miss["visit"] and
          int(op["ack"])-int(op["handled"])==49942600,"confirmation after use")
    check(Counter(x["status"] for x in rows(329,"action"))==Counter(use=83,awaiting=1) and
          Counter(x["status"] for x in rows(329,"rush"))==Counter(reach=82,missing=2),"inputs")
    for arm,series in enumerate(((27,41,41,41),(27,42,42,42))):
        check(tuple(total([x for x in rows(329,"fixed") if int(x["arm"])==arm and
                   int(x["seconds"])==s],"used") for s in (8,16,24,32))==series,"fixed")
    facts(330,2,False)
    ref=meta(328)["server"]
    test=meta(329)["server"]
    check(ref.keys()==test.keys() and {k for k in test if ref[k]!=test[k]}<={"counter.dll","chronon.jar"},"host")
    saved={x["job"]:x for x in rows(329,"bricks")}
    check(len(rows(330,"restart"))==len(rows(330,"click"))==2 and all(e["crossed"]=="2" and
        int(e["after"])==int(e["built"])+1 and all(e[k]==saved[e["trial"]][k] for k in ("built","left"))
        for e in rows(330,"restart")),"walking")
    print("20 protected clients and both saved edits checked")

if __name__=="__main__":
    (ROOT/".local").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT/".local") as folder:
        verify(Path(folder),("service328","direct329","walk330"),328,{})
    audit()
