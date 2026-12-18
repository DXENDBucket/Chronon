"""Require the old physical oracle, controller, host, and exact step-by-step observations."""
import json
import re
import gates131_report as prior
import matrix136_runs as current
from gates131_report import d,lab,check,write,cli,old


def inspect(path):
    raw=(path/"exercise.txt").read_text(encoding="ascii")
    match=re.fullmatch(r"lanes=524288 events=(\d+) transfers=(\d+) reserve=(\d+) earlier=(\d+) later=(\d+) canceled=(\d+) saves=9472\n",raw)
    check(match is not None and all(int(n)>0 for n in match.groups()),"adversarial steps")


def replay(text):
    ticks=[]
    current=[]
    for line in text.splitlines():
        if line.startswith("EV "):
            _,code,*fields=line.split()
            current.append((code,[list(map(int,f.split("/"))) for f in fields]))
        if line.startswith("LINE tick="):
            t=int(line.split()[1].split("=")[1])
            ticks.extend(dict(t=t,code=k,cells=v) for k,v in current)
            current=[]
    check(not current and len(ticks)==18 and {f["t"] for f in ticks}=={8,9,16},"timeline")
    return ticks


def report(root,out):
    path=root/"runs"
    m=old.manifest(path,["exercise.txt"]+[j+s for j in d.JOBS for s in (".bin",".txt")]+[j+".dat" for j in d.BASE])
    ref=json.loads((d.EXP/"runs/manifest.json").read_text())
    check(m["sources"]==current.sources() and all(m[k]==ref[k] for k in
          ("properties","flags","libraries","bundle","mappings","jobs","base_world","host")) and
          set(m["modules"])=={"matrix.jar","gate.jar"} and m["modules"]["gate.jar"]==ref["modules"]["gate.jar"]
          and m["modules"]["matrix.jar"]!=ref["modules"]["mod.jar"],"binary identity")
    inspect(path)
    rows=[]
    for j in d.JOBS:
        row=prior.verify(path,j)
        events=lambda p:[line for line in (p/(j+".txt")).read_text().splitlines() if line.startswith("EV ")]
        check(events(path)==events(d.EXP/"runs"),"previous observations")
        rows.append(row)
    write(dict(summary=rows),out)
    frames=replay((path/"Cwhole.txt").read_text())
    template=(current.EXP/"replay.template").read_text(encoding="utf8")
    (out/"replay.html").write_text(template.replace("__FRAMES__",json.dumps(frames)),encoding="utf8",newline="\n")


if __name__=="__main__":
    cli(report)
