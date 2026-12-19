"""Install the standalone Demo 9 with an optional LevelChunkTicks replacement."""
import argparse
import json
from pathlib import Path
import loader_power as power
from loader_power import lab,check
from bound192_runs import modified

QUEUE=power.SRC.parent/"ticks/WaveQueue.java"
HOOK=power.SRC.parent/"runtime9/Scheduling.java"


def sources():
    return power.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                            for p in (QUEUE,HOOK,Path(__file__),Path(__file__).with_name("bound192_runs.py"))}


def install(home,extra=None):
    def adapt(files,root):
        src=[*modified(files,root,{
            "Agent.java":[("        rules=Registry.load();","""        rules=Registry.load();
        chronon.ticks.Scheduling.install(jvm);"""),("        if(engine==null) engine=new Engine(server,rules);",
            "        if(engine==null) { chronon.ticks.Scheduling.verify(); engine=new Engine(server,rules); }")]}),
            QUEUE,HOOK]
        return src if extra is None else extra(src,root)
    power.install(home,extra=adapt)
    script=home/"live.py"
    body=script.read_text(encoding="utf8")
    for old,new in [
        ('    args=parser.parse_args()',"""    parser.add_argument("--wave",action="store_true",help="use the experimental ordered tick queue")
    args=parser.parse_args()"""),
        ("        marker.write_text(","""        if args.wave: opts.append("-Dchronon.wave=true")
        marker.write_text(""")]:
        check(body.count(old)==1,"launch arguments")
        body=body.replace(old,new)
    script.write_text(body,encoding="utf8",newline="\n")
    path=home/"install.json"
    lock=json.loads(path.read_text(encoding="utf8"))
    lock["files"]["live.py"]=lab.digest(script)
    path.write_text(json.dumps(lock,indent=2,sort_keys=True)+"\n",encoding="utf8",newline="\n")
    return lock["files"]


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    target=parser.parse_args().output
    install(target)
    print(f'python -S -X utf8 "{target/"live.py"}" --wave')
