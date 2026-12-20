"""Rebuild the movement, interaction, pairing, restart and ambiguity evidence offline."""
from pathlib import Path
import tempfile
from beyond_interference import ROOT,verify,trials,rows,check
from contact275_report import GRAVITY
from ground277_report import PAIRS
from reopen278_runs import JOBS

REPORTS=("contact275","layer276","ground277","reopen278","cell279")


def count(table,key):
    return sum(int(r[key]) for r in table)


def movement(n,expected):
    trials(n,2)
    sites=rows(n,"station")
    moves=rows(n,"moves")
    check(len(sites)==14 and count(sites,"gates")==len(moves) and
          all((r["send"]=="-1")==(r["handled"]=="-1") for r in moves),"movement coverage")
    check(tuple(count(sites,k) for k in ("gates","messages","fall","layer","saved"))==expected,
          "movement counts")
    slopes=[m for m in moves if float(m["dy"])==GRAVITY and float(m["y"])==-60]
    check(all((r["source"]=="missing" and r["tag"]=="fall" and r["before"]=="1"
               and float(r["after"])==-60+GRAVITY) or
              (r["source"] in ("layer","real") and r["tag"]=="stand" and float(r["after"])==-60)
              for r in slopes),"same input, different response")
    print(n,"gates/messages/drops/supported/built",*expected)


def guards():
    windows=rows(276,"cursor")
    check(len(windows)==2 and count(windows,"samples")==15194 and
          all(w["limited"]==w["errors"]=="0" for w in windows),"desktop clip")
    for n,num in ((276,4),(277,16),(278,8)):
        arms=rows(n,"guard")
        check(len(arms)==len({(r["job"],r["client"]) for r in arms})==num and
              all(int(r["grab"])>0 for r in arms),"pointer receipts")
        print(n,num,"clients, suppressed grab/warp",count(arms,"grab"),count(arms,"warp"))


def paired():
    cases=trials(277,8)
    sites=rows(277,"pairs")
    check(len(sites)==28 and {(r["control"],r["layer"]) for r in sites}==set(PAIRS),"pair coverage")
    for left,right in PAIRS:
        both=[p for p in sites if p["control"]==left]
        check({int(r["x"]) for r in both}==set(range(32,225,32)) and count(both,"off_served")==0,
              "paired target coverage")
        check(count(both,"change")==count(both,"on_saved")-count(both,"off_saved"),"effect")
        print(left,right,"built",count(both,"off_saved"),count(both,"on_saved"),
              "delta ms",*[round((float(cases[right][k])-float(cases[left][k]))/1000,3)
                             for k in ("mean_us","p95_us","p99_us")])
    for g in rows(277,"groups"):
        jobs=[pair[int(g["layer"])] for pair in PAIRS if pair[0][1]==g["scan"]]
        stops=[r for r in rows(277,"action") if r["job"] in jobs]
        check(len(stops)==int(g["attempts"])==7*len(jobs) and count(stops,"saved")==int(g["saved"]) and
              int(g["work"])==sum(int(g[k]) for k in ("player","unload","outside","engine","rest")) and
              int(g["tail_B"])==sum(int(cases[j]["tail_B"]) for j in jobs),"complete service")
        limits=[r for r in rows(277,"deadlines") if (r["scan"],r["layer"])==(g["scan"],g["layer"])]
        check([int(r["ms"]) for r in limits]==[100,250,500,1000,5000] and
              all(r["attempts"]==g["attempts"] and int(r["server"])==sum(
                  s["saved"]=="1" and 0<=int(s["server"])<=int(r["ms"])*1_000_000 for s in stops)
                  for r in limits) and limits[1]["server"]==g["within250"],"deadline denominator")
        print(g["scan"],g["layer"],"by 250 ms/ever/attempts",g["within250"],g["saved"],g["attempts"])
    top,=[r for r in rows(277,"slow") if r["job"]=="1BM"]
    check(top["step"]=="226" and top["x"]=="224" and
          int(top["work"])>=int(top["get_ns"])>4_000_000_000,"lost synchronous stall")


def summary():
    movement(275,(224,133,28,0,7))
    movement(276,(223,40,0,37,14))
    corrected=rows(275,"correction")
    check(len(corrected)==28 and all(r["source"]=="missing" and int(r["id"])>int(r["server_id"])
          for r in corrected) and count(rows(276,"cells"),"served")==74,"terrain")
    paired()
    guards()
    reopened=rows(278,"restart")
    check(len(reopened)==4 and len(rows(278,"site"))==28 and
          {(r["job"],int(r["source"]),r["trial"]) for r in reopened}==
          {(j,n,t) for j,(n,t) in JOBS.items()} and
          all(int(r["built"])+int(r["left"])==7 and r["users"]=="2" and
              r["physical"]=="40960" and r["native"]=="0" for r in reopened),"restart")
    print("cold worlds",[(r["job"],r["built"],r["left"]) for r in reopened])
    a,b=rows(279,"choice")
    check(a["template_y"]==b["template_y"]==a["actual_y"] and float(b["actual_y"])==-60+GRAVITY and
          a["retired"]==b["retired"]=="1","late divergence")
    print("279 same template, actual heights",a["actual_y"],b["actual_y"])


if __name__=="__main__":
    folder=ROOT/".local"
    folder.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder) as tmp:verify(Path(tmp),REPORTS,275,{})
    summary()
