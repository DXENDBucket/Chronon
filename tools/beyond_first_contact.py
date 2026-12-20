"""Rebuild every archived table and independently check the first-contact decisions."""
from pathlib import Path
import tempfile
from beyond_interference import ROOT,verify,trials,rows,check
from contact280_report import LIMITS
from flight283_report import FAMILIES
from reopen284_runs import JOBS

REPORTS=("contact280","door281","window282","flight283","reopen284")


def total(records,column):return sum(int(v[column]) for v in records)


def trace():
    before=rows(280,"contact")
    check(len(before)==56,"lost control")
    b=[r for r in before if r["job"][1]=="B"]
    check(len(b)==42 and sum(int(r["publish"])>250_000_000 for r in b)==18 and
          sum(int(r["publish"])<=250_000_000<int(r["send"]) for r in b)==17,"old deadlines")
    original,=[r for r in rows(280,"spike") if r["job"]=="1BM" and r["step"]=="226"]
    check(int(original["stage_gap"])==4_093_864_700 and original["gc"]=="0","old long interval")
    trials(281,2)
    blocks=rows(281,"blocking")
    check(len(blocks)==14 and all(int(v["get_ns"])==sum(int(v[k]) for k in ("direct","prior","other"))
          for v in blocks),"nested time")
    check(any(int(v["prior"])>0 for v in blocks),"lost predecessor")
    gate=rows(281,"door")
    check(len(gate)==14 and all(v["gate"]==v["passes"]=="1" and v["ack_blocked"]=="0" and
          int(v["send"])-int(v["full"])==sum(int(v[k]) for k in
          "neighbours scheduling postprocess sync mark next_pass selection".split()) for v in gate),"batch")
    hot=max(rows(281,"delays"),key=lambda v:int(v["elapsed"]))
    check((hot["job"],hot["site"],hot["kind"],hot["rx"],hot["rz"])==("2BM","96","direct","3","-1")
          and int(hot["queue"])>10_000_000_000 and int(hot["service"])<4_000_000,"storage")
    print("281 get/direct/preceding/other ms",*[round(total(blocks,k)/1e6,3)
          for k in ("get_ns","direct","prior","other")])
    print("281 FULL to send, neighbour portion ms",round((total(gate,"send")-total(gate,"full"))/1e6,3),
          round(total(gate,"neighbours")/1e6,3))


def exposure():
    a,b=rows(282,"summary")
    check([r["late"] for r in (a,b)]==["111","001"] and
          all((r["slots"],r["mixed"],r["fault"])==("40960","0110","01") for r in (a,b)),"write race")
    cases=trials(283,10)
    wins=rows(283,"window")
    points=rows(283,"contact")
    summaries=rows(283,"groups")
    check(len(points)==70 and len(summaries)==6 and len(rows(283,"paired"))==35,"input size")
    for study,pairs in FAMILIES.items():
        for arm in (0,1):
            g,=[r for r in summaries if r["study"]==study and int(r["arm"])==arm]
            jobs={pair[arm] for pair in pairs}
            windows=[w for w in wins if w["job"] in jobs and int(w["rx"])>0]
            sessions=[v for v in points if v["job"] in jobs]
            expected=0 if study=="empty" else 14336*len(jobs)
            check(total(windows,"done")==total(windows,"issued")==int(g["remote_visits"])==expected and
                  all(int(w["width"])==(32 if arm else 1) and w["before"]==w["after"]=="0"
                  for w in windows),"read count")
            check(total(sessions,"saved")==int(g["saved"]) and len(sessions)==int(g["attempts"])==
                  len(jobs)*7 and len(jobs)*768==int(g["n"]) and
                  int(g["work"])==sum(int(g[k]) for k in ("player","unload","outside","engine","rest"))
                  and int(g["unloading"])==sum(int(cases[j]["unloads"]) for j in jobs),"progress")
            thresholds=[v for v in rows(283,"first_missing") if v["study"]==study and int(v["arm"])==arm]
            check([int(v["ms"]) for v in thresholds]==list(LIMITS),"deadlines")
            for v in thresholds:
                ns=int(v["ms"])*1_000_000
                check(int(v["built"])==int(g["by"+v["ms"]])==
                      sum(r["saved"]=="1" and 0<=int(r["effect"])<=ns for r in sessions),"effect")
            print(study,arm,round(float(g["mean_ms"]),3),"ms, by 250/500/ever of",
                  g["by250"],g["by500"],g["saved"],g["attempts"],"unloads",g["unloading"])
    budget,tail=rows(283,"budget"),rows(283,"tail")
    check(len(budget)==len(tail)==60 and total(budget,"sustained")==0,"budget")
    last=[r for r in budget if r["phase"]=="5"]
    check({v["job"] for v in last}==set(cases) and total(last,"unloading")==0 and
          all(int(v["submitted"])>29_000_000 and int(v["simulated"])==128*163 for v in last),"last load")
    check(all(int(v["alloc"])<43_000_000 for v in tail if v["end"]=="768"),"recovery allocation")
    actions=rows(283,"action")
    check(len(actions)==70 and all(v["prediction"]=="0" for v in actions) and total(actions,"saved")==60,
          "prediction differs from commit")
    fixed=sorted((r for r in summaries if r["study"]=="fixed"),key=lambda r:r["arm"])
    check([int(r["by250"]) for r in fixed]==[2,10] and [int(r["unloading"]) for r in fixed]==[10579,19899]
          and int(fixed[0]["tail_B"])<int(fixed[1]["tail_B"]),"observed tradeoff")
    earlier,later=([r for r in points if r["job"]==j and r["x"]=="160"][0] for j in ("7BM","6BM"))
    check(earlier["status"]=="awaiting" and later["status"]=="use" and
          int(earlier["packet"])<int(earlier["ack"])<int(later["packet"]) and
          int(earlier["ack"])-int(earlier["packet"])==77600,"refusal")
    check(sum(v["status"]=="awaiting" and v["kind"]=="collision" for v in rows(283,"reason"))==8,
          "lost corrections")


def restore():
    for n,size in ((281,2),(283,10),(284,4)):
        guard=rows(n,"guard")
        check(len(guard)==len({(r["job"],r["client"]) for r in guard})==2*size and
              all(int(r["grab"])>0 for r in guard),"hidden JVM")
        print(n,len(guard),"clients, suppressed grab/warp",total(guard,"grab"),total(guard,"warp"))
    worlds=rows(284,"restart")
    check(len(worlds)==4 and len(rows(284,"site"))==28 and
          {(r["job"],int(r["source"]),r["trial"]) for r in worlds}==
          {(j,n,t) for j,(n,t) in JOBS.items()},"selected cold worlds")
    for v in worlds:
        built=sum(int(r["saved"]) for r in rows(283,"action") if r["job"]==v["trial"])
        check(built==int(v["built"]) and built+int(v["left"])==7 and
              v["users"]=="2" and v["physical"]=="40960" and v["native"]=="0","items")
    print("284 persisted and held",total(worlds,"built"),total(worlds,"left"))


if __name__=="__main__":
    folder=ROOT/".local"
    folder.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder) as temp:verify(Path(temp),REPORTS,280,{})
    trace()
    exposure()
    restore()
