"""Offline Beyond FULL audit, including the wider trace and both saved continuations."""
import json,tempfile
from pathlib import Path
from collections import Counter
from beyond_objects import ROOT,verify
from beyond_dispatch import rows,total
from beyond_feedback import guards
from visit255_report import check
from full_view import PAGE,render
import wide325_report

def wide(folder):
    root=ROOT/"experiments/325/wide"
    wide325_report.report(root,folder)
    expected={p.name for p in root.glob("*.csv")}
    check(expected and {p.name for p in folder.iterdir()}==expected,"supplement files")
    for name in sorted(expected):
        check((folder/name).read_bytes()==(root/name).read_bytes(),name)
    print("325/wide",len(expected),"outputs matched")

def meta(n):
    return json.loads((ROOT/f"experiments/{n}/runs/manifest.json").read_bytes())

def facts(n,count,trace):
    m=meta(n)
    guards(n,2*count)
    stock=[e for e in rows(n,"stock") if e["job"]!="seedGI"]
    check(len(stock)==count and all(e["native"]=="0" and e["routes"]=="1024" and
          e["physical"]==e["paid"]=="40960" for e in stock),"stock")
    if n==327:return
    ref=meta(319)
    check(all(m[k]==ref[k] for k in ("snapshot","java","os","cpu","flags","rebuilt_seed_sha256")),"factory")
    for j in m["jobs"]:
        check(all((f"{j}-{s}.csv.gz" in m["files"])==trace for s in ("dispatch","life236","reply325")),"trace")
    check(len(m["jobs"])==len(rows(n,"moves"))==count and len(rows(n,"fixed"))==count*4,"drives")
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

def audit():
    expected={"325":(72,276,0,28,26,235,46237337),"325/wide":(46301,812,5,192,16,19,84488526)}
    for n,(ok,fail,shared,long,held,active,attempts) in expected.items():
        facts(n,2,True)
        a=rows(n,"answers")
        k=Counter(z["origin"] for z in a)
        check(k==Counter(handle=ok,downgrade=fail,published=shared),"replies")
        check(all((z["result"]=="2")== (z["origin"]=="downgrade") and
              (z["origin"]!="downgrade" or int(z["retire_ns"])<=int(z["callback_ns"])<=int(z["complete_return_ns"]))
              for z in a),"actual result")
        check(len(rows(n,"shadow"))==fail,"nested replies")
        actual=[z for z in a if int(z["span_ns"])>=10**9]
        b=rows(n,"blocking")
        check(len(b)==len(actual)==long and all(z["origin"]=="handle" and
              0<=int(z["cancel"])<=int(z["resumed"]) for z in actual),"long waits")
        check(all(sum(int(z[f]) for f in ("packing_ns","offered_ns","work_or_listen_ns","feedback_ns","other_ns"))
              ==int(z["wait_ns"]) and int(z["offered_ns"])/int(z["wait_ns"])>=.9844 for z in b),"partition")
        check(total(rows(n,"leases325"),"with_refs")==held and total(rows(n,"leases325"),"holders")==active and
              total(rows(n,"leases325"),"covered")==attempts==total(rows(n,"leases325"),"attempts"),"holds")
        clock=rows(n,"period325")
        check(len(clock)==3078 and sum(int(z["full"]) for z in clock)==total(rows(n,"outstanding"),"full"),"dispatch")
        # A pick and its actual sends can straddle a stage boundary. Match picks per stage, sends over the run.
        for j in ("0BM","1BM"):
            timeline=[z for z in clock if z["job"]==j]
            s,=[x for x in rows(n,"outstanding") if x["job"]==j]
            check(total(timeline,"items")==int(s["requests"]) and total(timeline,"batches")==int(s["batches"]),"items")
        for item in rows(n,"dispatch"):
            period=[z for z in clock if z["job"]==item["job"] and (int(z["tick"])-1)//128==int(item["stage"])]
            check(total(period,"batches")==int(item["pick"]) and
                total(period,"packing")+total(period,"offered")==int(item["target_ns"]),"batch clocks")
    reuse=rows("325/wide","shared325")
    check(len(reuse)==5 and all(0<=int(z["cancel"])<int(z["later"])<=int(z["published"]) and
           int(z["callback_gap_ns"])>0 for z in reuse),"cancellation is not disposal")
    check(sum(total(rows(n,"outstanding"),"requests") for n in (325,"325/wide"))==228943,"channel requests")
    check(total(rows(325,"passes"),"waiting")==195,"asynchronous turnover")
    selected=[(z["phase"],z["tick"],z["want"],z["rank"]) for z in rows(325,"choices") if z["work"]=="2542"]
    check(selected==[("tail","768","45","33"),("last","850","45","45"),("won","851","45","45")],"last turn")
    check(PAGE.read_text(encoding="utf8")==render(),"explorer")
    facts(326,6,False)
    outcomes={x["group"]:x for x in rows(326,"outcome") if x["group"]!="ordinary"}
    check({k for k,v in outcomes.items() if int(v["last128"])}=={"1BM","3BM","4BM"} and
        all((int(x["last128"])>0)==(int(x["tail_done"])==0) and
            x["first"]=="7" and x["built32"]=="14" and x["single"]=="0" for x in outcomes.values()),"mixed pairs")
    check([float(outcomes[str(i)+"BM"]["mean_ms"])<float(outcomes[str(i+1)+"BM"]["mean_ms"])
           for i in (0,2,4)]==[True,True,False],"reverse pair")
    check(total(rows(326,"moves"),"moved")==68047 and
          total([e for e in rows(326,"moves") if e["changed"]=="1"],"copied")==62,"move counts")
    check(all(x["status"]=="use" for x in rows(326,"action")) and
          Counter(x["status"] for x in rows(326,"rush"))==Counter(reach=80,missing=4),"inputs")
    facts(327,2,False)
    for n in (326,"325/wide"):
        # The native counter is recompiled for each stage. The wide agent also observes more tasks.
        ref=meta(325)["server"]
        trial=meta(n)["server"]
        check(ref.keys()==trial.keys() and {k for k in trial if ref[k]!=trial[k]}==
              ({"counter.dll"} if n==326 else {"counter.dll","chronon.jar"}),"host binaries")
    saved={x["job"]:x for x in rows(326,"bricks")}
    check(len(rows(327,"restart"))==len(rows(327,"click"))==2 and all(e["crossed"]=="2" and
        int(e["after"])==int(e["built"])+1 and all(e[k]==saved[e["trial"]][k] for k in ("built","left"))
        for e in rows(327,"restart")),"walking")
    print("24 protected clients, 220 waits and two reopens checked")

if __name__=="__main__":
    (ROOT/".local").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT/".local") as folder:
        root=Path(folder)
        verify(root,("reply325","move326","walk327"),325,{})
        wide(root/"wide")
    audit()
