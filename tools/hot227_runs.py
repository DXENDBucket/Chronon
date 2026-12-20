"""Diagnose campaign 223's 451,584-byte plateau and 220's null-save unload spikes."""
from pathlib import Path
from unittest.mock import patch
import re
import scan220_runs as scan
import subset223_runs as sub
from cover219_runs import lab,check,modified
import cover219_runs as base

EXP=lab.ROOT/"experiments/227"
JAVA=[EXP/"Hot227.java",EXP/"Flight227.java"]
JOBS="0BU 0AU 0DU 0BT 0BN 1BN".split()
NORMAL="1BN"


def sources():
    return scan.sources()|sub.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                                        for p in (*JAVA,Path(__file__))}


def instrument(paths,root):
    paths=sub.instrument(paths,root)
    # A second bridge only for the controlled within-JVM contrast. Retain
    # the exact original MappedAccess.cable class for all other jobs.
    mapped=next(f for f in paths if f.name=="MappedAccess.java").read_text(encoding="utf8")
    check(mapped.count("var p=new jd(x,y,z);")==1 and mapped.count("MappedAccess")==1,"bridge")
    variant=root/"MappedProbe227.java"
    variant.write_text("import chronon.live.Hot227;\n"+mapped.replace("MappedAccess","MappedProbe227")
        .replace("    public boolean cable(", """    private final jd[] positions=new jd[32768];
    private final long size=Hot227.size(new jd(0,0,0));
    { System.out.println("HOT227 size "+size+" slots "+Hot227.size(positions)); }
    public boolean cable(""").replace("var p=new jd(x,y,z);","""int i=Hot227.cursor++;
        jd p;
        if(Hot227.force) {
            p=new jd(x,y,z);
            Hot227.escaped=p;
        } else {
            p=i<positions.length?positions[i]:null;
            if(p==null || p.u()!=x || p.v()!=y || p.w()!=z) {
                p=new jd(x,y,z);
                if(i<positions.length) positions[i]=p;
                Hot227.miss++;
            }
        }"""),encoding="utf8",newline="\n")
    return [*modified(paths,root,{
        "Access.java":[('class Bridge extends ClassLoader {',
                        'String impl=Hot227.dual?"MappedProbe227":"MappedAccess";\n        class Bridge extends ClassLoader {'),
                       ('defineClass("MappedAccess",','defineClass(impl,'),
                       ('getResourceAsStream("/MappedAccess.class")','getResourceAsStream("/"+impl+".class")')],
        "Agent.java":[("Subset223.premain(jvm);","""Subset223.premain(jvm);
        Scan220.premain(jvm);
        Hot227.premain(jvm);"""),
            ("        engine.tick();","""        Hot227.enter(0);
        engine.tick();
        Hot227.exit(0);""")],
        "Loop.java":[("        Cover.step(index);","""        Hot227.step(index,now);
        Scan220.step(index);
        Cover.step(index);""")],
        "Engine.java":[("        long start=System.nanoTime();\n        trunks.scan(layout,game);",
"""        Hot227.wave();
        Hot227.enter(1);
        long start=System.nanoTime();
        trunks.scan(layout,game);"""),
            ("        topology=System.nanoTime()-start;","""        topology=System.nanoTime()-start;
        Hot227.exit(1);
        Hot227.enter(2);"""),
            ("        if(dirty) game.publish(b,layout,depot);","""        Hot227.exit(2);
        if(dirty) {
            Hot227.enter(3);
            game.publish(b,layout,depot);
            Hot227.exit(3);
        }""")]}),variant,scan.SCAN,*JAVA]


def switches(j):
    check(j in JOBS,"unknown job")
    return ["-Dhot227=true","-Dunload227="+str(not j.endswith("U")).lower(),
            "-Ddual227="+str(j[1]=="D").lower(),"-Dsubset223="+("array" if j[1]=="A" else "off"),
            "-Dscan220="+("off" if j.endswith("U") else "trace")]


def sample(home,out,j,port,args):
    raw=base.g.qa.runtime
    def runtime(folder):
        live=raw(folder)
        configure=live.properties
        def configure_world(where,p):
            configure(where,p)
            if j==NORMAL:
                props=where/"server.properties"
                text=props.read_text(encoding="ascii")
                for key in ("spawn-monsters","spawn-animals"):
                    check(text.count(key+"=false")==1,"spawn property")
                    text=text.replace(key+"=false",key+"=true")
                check(text.count("difficulty=peaceful")==1,"difficulty")
                props.write_text(text.replace("difficulty=peaceful","difficulty=normal"),encoding="ascii",newline="\n")
        live.properties=configure_world
        return live
    with patch.object(base.g.qa,"runtime",runtime):
        info=base.sample(home,out,j,port,args,extra=switches(j))
    keys=("difficulty","view-distance","simulation-distance","spawn-monsters","spawn-animals")
    actual=[line for line in (home/"server.properties").read_text(encoding="ascii").splitlines()
            if line.partition("=")[0] in keys]
    log=(home/"trial.log").read_text(encoding="utf8",errors="replace")
    hooks=re.findall(r"(?:HOT227 |SCAN220 |SUBSET223 )[^\r\n]*",log)
    (out/(j+"-hot.txt")).write_text("\n".join(sorted(actual)+switches(j)+sorted(hooks))+"\n",
                                      encoding="ascii",newline="\n")
    for label in ("hot227","flight227"):
        base.record(home,out,j,label)
    if not j.endswith("U"):
        base.record(home,out,j,"scan220")
    return info


if __name__=="__main__":
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
