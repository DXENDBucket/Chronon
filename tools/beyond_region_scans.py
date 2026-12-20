"""Rebuild the original masks, adversarial traces, real pairs, seam and gameplay."""
from pathlib import Path
import tempfile
from beyond_objects import ROOT,verify
from beyond_first_visit import rows,check

REPORTS=("bitmap261","blank262","empty263","seam264","cold265","place266","edge267","packet268")


def summary():
    remote=[v for v in rows(261,"regions") if int(v["rx"])>0]
    check(len(remote)==14 and sum(int(v["columns"]) for v in remote)==14336 and
          all(v["channel"]==v["reads"]==v["parses"]=="0" for v in remote),"empty mailbox work")
    print("empty region mailbox totals, ms",*[round(sum(int(v[k]) for v in remote)/1e6,3)
        for k in ("queue","service","wake")])
    late=[v for v in rows(262,"responses") if v["case"]=="late"]
    check([(v["site"],v["shadow"],v["early"]) for v in late]==
          [("during","1","0"),("cached","1","0"),("cold","1","1")],"lost counterexample")
    for n,count in ((261,1),(263,9),(266,2),(268,2)):
        stock=rows(n,"stock")[1:]
        trials=[v for v in rows(n,"timing") if v["scope"]=="loop" and v["scene"]==v["part"]=="all"]
        check(len(stock)==len(trials)==len(rows(n,"after"))==count and
              all((s["physical"],s["native"])==("40960","0") for s in stock) and
              all((s["n"],s["sent"],s["checks"])==("768","40960","98304") for s in trials),"factory")
    pairs={v["job"]:v for v in rows(263,"paired") if v["primary"]=="1"}
    check(len(pairs)==6 and all(v["receipts"]=="1" for v in pairs.values()),"missing clients")
    for i in range(1,4):
        a,b=(pairs[str(i)+m+"M"] for m in "BE")
        print(i,"first visit ms",a["first_ms"],b["first_ms"],"loop delta ms",
              round(float(b["mean_ms"])-float(a["mean_ms"]),3),"joint",a["both"],b["both"])
    check(all(v["eligible"]=="14" and v["visitors"]==("14" if v["job"][1]=="E" else "14336")
              for v in rows(263,"work")),"unexpected workload")
    print("old-terrain calls",rows(264,"generation"))
    check(all((r["slate"],r["stone"],r["receipt"])==("264","280","280") for r in rows(265,"timeline"))
          and rows(265,"cold")[0]["credits"]=="0","unexpected duplicate or late receipt")
    print("Demo 12 receipt",[(v["job"],v["receipt"]) for v in rows(265,"timeline")])
    print("client interaction",rows(266,"bricks"))
    packets=rows(268,"packet")
    check(len(packets)==14 and sum(v["status"]=="awaiting" for v in packets)==2 and
          all(v["status"] in ("use","awaiting") and int(v["saved"])==int(v["status"]=="use") and
              int(v["ack"])>=0 for v in packets),"packet evidence")
    print("packet",[(v["job"],v["x"],v["status"]) for v in packets if v["status"]!="use"])
    initial=rows(267,"edge")
    check(len(initial)==8 and all(v["shadow_blocks"]==v["shadow_biomes"]=="0" for v in initial),"construction")
    print("first construction",*[sum(int(v[k]) for v in initial) for k in
          ("blocks","biomes","plain_blocks","plain_biomes","shadow_blocks","shadow_biomes")])


if __name__=="__main__":
    folder=ROOT/".local"
    folder.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder) as tmp:verify(Path(tmp),REPORTS,261,{})
    summary()
