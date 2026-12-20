"""Game-time command replay on a recovered Demo 12 checkpoint, without a player client."""
import argparse
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import tempfile
from unittest.mock import patch

import play254_runs as notify
import relay237_runs as r
from relay237_runs import lab,check,build

EXP=lab.ROOT/"experiments/257"
JAVA=EXP/"Fixed.java"
SCHEDULE=[(group,arm) for group in ("normal","edge","plain")
          for arm in (reversed(r.ARMS) if group=="edge" else r.ARMS)]+[("lease","burst")]
PROOF=r"(?:FIXED \w+ \d+ \d+ \d+|\[Server\] PREVIEW_\w+)"


def sources():
    return notify.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                             for p in (JAVA,EXP/"Plan.md",Path(__file__))}


def script(group,arm):
    rows=[]
    def add(t,key,cmd):
        rows.append((t,key,cmd))
    def mark(t,key,condition):
        add(t,key,"execute "+condition+" run say VERIFIED_"+key)
    mark(0,"COLD","unless loaded 7 -60 4 unless loaded "+r.REMOTE)
    if group=="lease":
        add(0,"grant","+")
        add(14,"release","-")
    for n,opening in enumerate((2,21,42,59,73,94)):
        for i in range(5):
            req=n*10+i+1
            for k,command in enumerate((f"chronon observe 0 {req}",f"chronon observe 6 {1000+req}",
                                        "chronon dispatch 6")):
                add(opening+i,f"q{req}_{k}",command if arm=="burst" else ".")
    for word in ("if","unless"):
        add(11,word,"execute "+word+" loaded "+r.REMOTE+" run say PREVIEW_"+word)
    add(15 if group=="edge" else 12,"east",r.EAST)
    mark(32,"BROKEN",r.THERE+" unless loaded 7 -60 4 unless items block 536 -60 7 container.0 *")
    add(35,"repair",r.JOIN)
    mark(48,"FILTER",r.SLATE+" unless items block 536 -60 7 container.* minecraft:stone_bricks")
    add(51,"remove","item replace block 536 -60 7 container.1 with air")
    add(51,"stone",f"chronon collect 6 0 4 {r.SL} stone")
    mark(64,"PAID",r.SLATE+" "+r.STONE+" unless loaded 7 -60 4")
    add(68,"drop","forceload remove 512 0 543 15")
    add(100,"done",".")
    return "".join(f"{t} {key} {cmd}\n" for t,key,cmd in sorted(rows,key=lambda row:row[0]))


def compile_agent(work):
    target=work/"fixed.jar"
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        subprocess.run([lab.BIN/"javac","-proc:none","--add-exports",build.base.EXPORT,
                        "-d",tmp,JAVA],check=True)
        build.base.jar(target,Path(tmp),{"META-INF/MANIFEST.MF":
            b"Manifest-Version: 1.0\r\nPremain-Class: chronon.probe.Fixed\r\n\r\n"})
    return target


def run(args):
    work,out=args.work.resolve(),args.output.resolve()
    for path in (work,out):
        check(path.is_relative_to(lab.WORK.resolve()) and not path.exists(),"new workspace required")
        path.mkdir(parents=True)
    gate=notify.compile_agent(work)
    fixed=compile_agent(work)
    r.observer(work)
    data=out/"data"
    data.mkdir()
    check(args.source.resolve().is_relative_to(lab.WORK.resolve()),"isolated source")
    hold=args.source.resolve()
    # All forks use the same pre-exercise generation. Validate its four centres and depot separately.
    source_files={}
    reference=EXP.parent/"254/runs/relay/data"
    for f in reference.glob("hold*"):
        if f.suffix==".txt":continue
        source_files[f.name]=lab.digest(f)
    first=None
    with patch.object(r.prior,"ORDER",r.ten.ORDER):
        for group,arm in SCHEDULE:
            key=group+"_"+arm
            print(key,flush=True)
            home=work/key
            r.fork(hold,home)
            world=home/"world"
            actual=lab.manifest(world)
            if first is None:
                first=actual
                r.ten.build.power.legacy.shared.snapshot(world,data,"hold")
                for x in (1,32,33):
                    records=r.nbt.region((world/f"region/r.{x//32}.0.mca").read_bytes())
                    (data/f"hold-{x}.bin").write_bytes(records[x%32])
                if not args.new_hold:
                    check(all(lab.digest(data/name)==v for name,v in source_files.items()),"wrong 254 generation")
            check(first==actual,"checkpoint mismatch")
            payload=out/(key+".cmds")
            payload.write_text(script(group,arm),encoding="ascii",newline="\n")
            flags=[f'"-javaagent:{work.as_posix()}/witness.jar"',f'"-javaagent:{fixed.as_posix()}={payload.as_posix()}"']
            if arm=="disabled":flags.append("-Dchronon.noInspect=true")
            if group!="plain":flags.append(f'"-javaagent:{gate.as_posix()}={out.as_posix()}/{key}.status"')
            with patch.dict(os.environ,JDK_JAVA_OPTIONS=" ".join(flags)),r.prior.Live(home,args.port,key) as s:
                s.wait("FIXED done ",timeout=40)
                r.detached(s,{32,33})
                r.mark(s,"RETURN","unless loaded 7 -60 4 unless loaded "+r.REMOTE)
                s.sync("save-all flush")
            r.save(s,data,key)
            # Include real wave boundaries for independent checking of where each command landed.
            rows=re.findall(PROOF+r"|LIVE (?:pipes|move|relay)=[^\r\n]*",s.read())
            (out/(key+".log.txt")).write_text("\n".join(rows)+"\n",encoding="ascii",newline="\n")
        with patch.dict(os.environ,JDK_JAVA_OPTIONS=f'"-javaagent:{work.as_posix()}/witness.jar"'):
            r.cold(work/"lease_burst",data,args.port)
    meta=dict(base=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),
        os=platform.platform(),java=subprocess.check_output([lab.BIN/"java","-version"],text=True,stderr=subprocess.STDOUT),
        flags=lab.FLAGS,sources=sources(),port=args.port,world=first,replay254=not args.new_hold,
        agent=lab.digest(fixed),gate=lab.digest(gate),server=lab.digest(hold/"chronon.jar"),
        mods=lab.manifest(hold/"mods"),witness=lab.digest(work/"witness.jar"),files=lab.manifest(out))
    (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="ascii",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("output","work","source"):parser.add_argument(name,type=Path)
    parser.add_argument("--new-hold",action="store_true",help="use a newly staged equivalent fixture")
    parser.add_argument("--port",type=int,default=25257)
    run(parser.parse_args())
