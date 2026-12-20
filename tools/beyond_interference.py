"""Rebuild the supporting tables and check the service, inventory and cold-world evidence."""
from pathlib import Path
import tempfile
from beyond_objects import ROOT,verify
from beyond_first_visit import rows,check
from service272_report import PAIRS

REPORTS=("repeat270","inline271","service272","return273","order274")


def trials(n,size):
    cases={v["job"]:v for v in rows(n,"trial")}
    ids=set(cases)
    check(len(ids)==size and all((v["n"],v["sent"],v["checks"])==("768","40960","98304")
                                 for v in cases.values()),"factory operations")
    def joined(k):
        table=rows(n,k)
        check(len(table)==size and {v["job"] for v in table}==ids,k)
        return {v["job"]:v for v in table}
    stock=rows(n,"stock")[1:]
    check(len(stock)==size and {v["job"] for v in stock}==ids and
          all(v["physical"]=="40960" and v["native"]=="0" for v in stock),"factory inventory")
    check(len(rows(n,"unvisited"))==2*size and all(int(v["records"])==0 for v in rows(n,"unvisited")),"preview")
    tail=joined("after")
    actions=joined("bricks")
    player=joined("experience")
    costs={v["job"]:v for v in rows(n,"cost") if int(v["round"])==n and v["phase"]=="-1"}
    for j,trial in cases.items():
        check(abs(int(costs[j]["work"])-float(trial["mean_us"])*768000)<1 and
              costs[j]["unload"]==trial["unload_ns"] and
              costs[j]["simulated"]==trial["simulations"] and
              int(tail[j]["span"])>36_000_000_000 and trial["tail_B"]==tail[j]["alloc"],"timing")
        a=actions[j]
        p=player[j]
        check(a["attempts"]==p["submitted"]=="7" and
              a["server"]==a["saved"]==p["saved"] and
              int(a["saved"])+int(a["left"])==7 and
              int(a["skipped"])==(14 if j[1]=="E" else 0),"survival")
        pk=[v for v in rows(n,"packet") if v["job"]==j]
        check({int(v["x"]) for v in pk}==set(range(32,225,32)) and all(
            0<=int(v["packet"])<=int(v["handled"]) and
            ((n in (272,277,281,283,285,287) and v["status"]=="reach" and v["saved"]=="0" and int(v["cut"])<=int(v["packet"]) and
              float(v["server_x"])!=float(v["client_x"])) or
             (int(v["handled"])<int(v["cut"]) and
              ((v["status"]=="awaiting" and v["saved"]=="0" and int(v["ack"])>=int(v["handled"])) or
               (v["status"]=="use" and v["saved"]=="1" and 0<=int(v["ack"])<int(v["packet"]))))) for v in pk),
            "use, confirmation or time")
    print(n,size,"trials, saved",sum(int(a["saved"]) for a in actions.values()),"of",7*size)
    return cases


def summary():
    trials(270,6)
    start=rows(270,"start")
    for n,want in ((263,[163,163,163,164,166,166]),(270,[163]*6)):
        a=sorted(int(r["simulated"]) for r in start if int(r["round"])==n and r["step"]=="131")
        check(a==want,"unstable simulation count example")
    bad=next(v for v in rows(270,"delta") if v["round"]=="263" and v["phase"]=="-1" and
             v["left"]=="3BM" and v["right"]=="3EM")
    print("263 pair 3, delta ms",*[round(int(bad[k])/1e6,2) for k in ("work","player","unload","outside","engine","rest")])
    trials(271,2)
    for d in rows(271,"drain"):
        j=d["job"]
        s=[v for v in rows(271,"service") if v["job"]==j]
        check(len(s)==8 and s[-3]["outstanding"]==d["late"] and s[-2]["outstanding"]=="0" and
              s[-1]["outstanding"]=="0" and d["shutdown"]=="0","drain")
        print(j,"formal/late/last",d["formal"],d["late"],d["last"])
    check("VerifyError" in (ROOT/"experiments/272/rejected.txt").read_text(),"lost startup failure")
    cases=trials(272,8)
    for l,r in PAIRS:
        print(l,r,"delta ms",*[round((float(cases[r][k])-float(cases[l][k]))/1000,3)
                                   for k in ("mean_us","p95_us","p99_us")])
    for arm in rows(272,"groups"):
        selected=[v for j,v in cases.items() if j[1]==arm["scan"] and int(j[0])%2==int(arm["caller"])]
        check(len(selected)==int(arm["trials"]) and int(arm["ticks"])==len(selected)*768 and
              sum(int(v["over50"]) for v in selected)==int(arm["over50"]) and
              int(arm["work"])==sum(int(arm[k]) for k in ("player","unload","outside","engine","rest")) and
              int(arm["attempts"])==sum(int(arm[k]) for k in ("saved","awaiting","departed")),"arm")
    causes=rows(272,"reason")
    check(len(causes)==56 and {r["job"] for r in causes}==set(cases),"position coverage")
    print("awaiting by cause",[(k,sum(r["status"]=="awaiting" and r["kind"]==k for r in causes))
          for k in ("collision","speed","other")])
    restarts=rows(273,"restart")
    check(len(restarts)==4 and len(rows(273,"site"))==28 and all(int(r["left"])+int(r["built"])==7
          and r["users"]=="2" and r["physical"]=="40960" for r in restarts),"cold world")
    print("normal restarts",[(r["job"],r["built"],r["left"]) for r in restarts])
    diffs=[v for v in rows(274,"compare") if v["consistent_rank"]=="1" and v["changed"]=="1"]
    check([(v["rankB"],v["same"],v["turns_before_B"],v["worker"],v["caller"]) for v in diffs]==
          [("10","0",gap,"BA","AB") for gap in ("0","1")],"lost order counterexample")
    print("274 same input, winner differs on",len(diffs),"valid schedules")


if __name__=="__main__":
    folder=ROOT/".local"
    folder.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder) as tmp:verify(Path(tmp),REPORTS,270,{})
    summary()
