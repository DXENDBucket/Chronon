"""Run the first four paced inputs from experiment 01 with independent host validation."""
import argparse
import csv
import gzip
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

import lab

EXP=lab.ROOT/"experiments/47"
OLD=lab.ROOT/"experiments/01"
REF=OLD/"results/capacity"
SNAP=OLD/"results/snapshot.zip"
JAR=lab.ROOT/"dist/chronon-neoforge-1.21.1-0.1.0-alpha.5.jar"
FIXTURE=OLD/"src/chronon/Fixture.java"
SENSORS=OLD/"src/chronon/core/Sensors.java"
JAVA=[EXP/"Pace47.java",EXP/"Stages47.java"]
PLAN=(REF/"plan.csv").read_text().splitlines()[:4]
ORDERS=["HIB","IBH","BHI"]
JOBS=[(i,o,k) for i,o in enumerate(ORDERS)
      for k in (("light","detail") if i!=1 else ("detail","light"))]
EXTRA=["Children47","World47","Chunks47","Tracking47","Hooks47"]
BENCH=440


def check(condition,message):
    if not condition:
        raise ValueError(message)


def sources():
    files=[Path(__file__),*JAVA,FIXTURE,SENSORS,SNAP,JAR,REF/"plan.csv",REF/"environment.json",
           REF/"1-base.csv.gz",REF/"1-index.csv.gz",Path(lab.__file__)]
    return {p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in files}


def fixture():
    # Retain the original generator, motion, invalidation and getEntities/index bodies.
    src=FIXTURE.read_text(encoding="utf8")
    src=src[:src.index("    void run(int t)")] + """    long motion;
    void inputs(int t) {
        motion=1;
        moved=crossed=reused=0;
""" + src[src.index("        for (ArmorStand a : actors) {\n            if (rng"):src.index("        long mid =")] + """    }

""" + src[src.index("    void checkTicking"):]
    return (src.replace("private final ServerLevel world","final ServerLevel world")
               .replace("private final AABB[] boxes","final AABB[] boxes")
               .replace("        moved++;","""        moved++;
        motion=31*motion+a.getUUID().getLeastSignificantBits();
        motion=31*motion+Double.doubleToLongBits(a.getX());
        motion=31*motion+Double.doubleToLongBits(a.getZ());"""))


def build(tmp):
    classes=tmp/"classes"
    classes.mkdir()
    generated=tmp/"Fixture.java"
    generated.write_text(fixture(),encoding="utf8",newline="\n")
    cp=[JAR,lab.WORK/lab.NF/"neoforge-21.1.228-server.jar"]
    cp.extend(p for p in sorted(lab.LIB.rglob("*.jar")) if not p.name.endswith(("-unpacked.jar","-slim.jar")))
    args=["-proc:none","-encoding","UTF-8","--release","21","-d",classes,"-classpath",
          os.pathsep.join(p.as_posix() for p in cp),*JAVA,generated,SENSORS]
    argfile=tmp/"javac.args"
    argfile.write_text("\n".join('"'+str(a).replace("\\","/")+'"' for a in args),encoding="utf8")
    subprocess.run([lab.BIN/"javac","@"+str(argfile)],check=True)
    hashes=lab.manifest(classes)
    mods={}
    for kind in ("light","detail"):
        path=tmp/(kind+".jar")
        with zipfile.ZipFile(path,"w") as jar:
            for name in hashes:
                jar.write(classes/name,name)
            jar.writestr("META-INF/neoforge.mods.toml",'''modLoader="javafml"
loaderVersion="[4,)"
license="All Rights Reserved"
[[mods]]
modId="chronon_paced_lab"
version="0.1.0"
displayName="Paced experiment"
[[mixins]]
config="paced47.mixins.json"
''')
            mixins=["Tick47"]+(EXTRA if kind=="detail" else [])
            jar.writestr("paced47.mixins.json",json.dumps({"required":True,"minVersion":"0.8",
                        "package":"chronon.mixin","compatibilityLevel":"JAVA_21","mixins":mixins,
                        "injectors":{"defaultRequire":1}}))
        mods[kind]=path
    return mods,hashes


def records(path):
    with gzip.open(path,"rt",encoding="utf8") as inp:
        return list(csv.DictReader(inp))


def validate(rows):
    check(len(rows)==BENCH,"validation length")
    by={(r["phase"],r["t"]):r for r in rows}
    check(len(by)==BENCH,"validation coverage")
    n=0
    for mode in ("base","index"):
        for old in records(REF/f"1-{mode}.csv.gz"):
            key=old["phase"],old["t"]
            if old["phase"] not in [s.split(",")[0] for s in PLAN]:
                continue
            r=by[key]
            for k,v in (("legacy","hash"),("moved","moved"),("crossed","crossed"),
                        ("tests","tested"),("hits","returned"),("reused","reused")):
                if k=="reused" and mode=="base":
                    continue
                check(r[k]==old[v],f"experiment 01 mismatch {key} {k}")
            n+=1
    check(n==2*(240+4),"historical samples")


def match(rows,oracle,order):
    check(len(rows)==len(order)*BENCH,"sample count")
    for i,r in enumerate(rows):
        a=oracle[i%BENCH]
        mode=order[i//BENCH]
        check(r["path"]==mode and int(r["tick"])==60+i,"position")
        for k in ("phase","t","moved","crossed","motion","tests","hits","predicates","results"):
            check(r[k]==a[k],f"mismatch tick {i} {mode} {k}")
        check(r["reused"]==(a["reused"] if mode=="I" else "0"),"reuse")
        check(r["route"]==dict(H="HOST",I="INDEX",B=a["route"])[mode],"route")


def execute(work,mods,source,order,kind,file):
    print("Starting",order,kind,flush=True)
    shutil.copytree(lab.LIB,work/"libraries")
    shutil.copytree(source,work/"world")
    (work/"mods").mkdir()
    for jar in [JAR,mods[kind]]:
        shutil.copyfile(jar,work/"mods"/jar.name)
    shutil.copyfile(lab.HOST/"eula.txt",work/"eula.txt")
    (work/"server.properties").write_text(lab.PROPS,encoding="ascii")
    (work/"plan.csv").write_text("\n".join(PLAN)+"\n",encoding="ascii")
    log=lab.WORK/f"pace47-{file.stem}.log"
    args=[lab.BIN/"java",*lab.FLAGS,"-Dchronon.order="+order,"-Dchronon.detail="+str(kind=="detail").lower(),
          "@"+lab.ARGS.as_posix(),"nogui"]
    with log.open("wb") as out:
        rc=subprocess.run(args,cwd=work,stdout=out,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,timeout=360)
    text=log.read_text(encoding="utf8",errors="replace")
    check(not rc.returncode and text.count("PACED47 ")==4*len(order) and
          text.count(f"DONE47 {BENCH*len(order)}")==1 and "Failed to save" not in text,str(log))
    file.write_bytes(gzip.compress((work/"ticks.csv").read_bytes(),mtime=0))
    return records(file)


def main(out):
    check("eula=true" in (lab.HOST/"eula.txt").read_text().splitlines(),"configured server required")
    out.mkdir(parents=True,exist_ok=False)
    ref=json.loads((REF/"environment.json").read_text())
    check(lab.manifest(lab.LIB)==ref["libraries"] and lab.PROPS==ref["server_properties"]
          and lab.FLAGS==ref["flags"] and lab.manifest(OLD/"src")==ref["src"],"host drift")
    java=subprocess.check_output([lab.BIN/"java","-version"],text=True,stderr=subprocess.STDOUT)
    check(java.split()==ref["java"].split(),"java drift")
    meta=dict(base=subprocess.check_output(["git","rev-parse","HEAD"],text=True,cwd=lab.ROOT).strip(),
              java=java,sources=sources(),plan=PLAN,order=JOBS,flags=lab.FLAGS,logical=os.cpu_count())
    if os.name=="nt":
        meta["hardware"]=subprocess.check_output(["powershell.exe","-NoProfile","-Command",
           "(Get-CimInstance Win32_Processor).Name; (Get-CimInstance Win32_OperatingSystem).TotalVisibleMemorySize;"
           "[Environment]::OSVersion.Version.ToString()"],text=True).splitlines()
    with tempfile.TemporaryDirectory(dir=lab.WORK) as temp:
        tmp=Path(temp)
        source=tmp/"snapshot"
        with zipfile.ZipFile(SNAP) as z:
            z.extractall(source)
        check(lab.manifest(source)==ref["snapshot"],"world drift")
        mods,meta["classes"]=build(tmp)
        with tempfile.TemporaryDirectory(dir=tmp) as work:
            oracle=execute(Path(work),mods,source,"V","detail",out/"verify.csv.gz")
            validate(oracle)
        for f,order,kind in JOBS:
            with tempfile.TemporaryDirectory(dir=tmp) as work:
                rows=execute(Path(work),mods,source,order,kind,out/f"{f}-{kind}.csv.gz")
                match(rows,oracle,order)
        check(meta["sources"]==sources(),"driver changed")
    meta["files"]=lab.manifest(out)
    (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    main(parser.parse_args().output)
