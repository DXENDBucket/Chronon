"""Fresh JVMs, frozen content jars and identical 20 TPS inputs for experiment 49."""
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

from guard49_contract import EXP, build, environment, h, check, lab

STAGES=[("idle",0,128,224),("sparse",64,64,160),("busy",4096,96,192),
        ("feed",512,33,129),("again",0,32,128)]
VERIFY=[(name,n,0,33 if name=="feed" else 16) for name,n,_,_ in STAGES]
ORDERS=("DAB","BDA","ABD","BA")
JOBS=["vA","vB"]+[str(p)+mode for p,order in enumerate(ORDERS) for mode in order]
JAVA=[EXP/"Bench49.java",EXP/"Hooks49.java"]


def sources():
    return h.sources() | {p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in
        [Path(__file__),*JAVA,EXP/"Observe49.java",EXP/"contract/manifest.json",EXP/"observe/manifest.json",
         *(lab.ROOT/"tools"/f"guard49_{k}.py" for k in ("contract","observe"))]}


def plan(job):
    if job.startswith("v"):
        return VERIFY
    return STAGES[:1] if job.endswith("D") else STAGES


def probes(tmp,ref):
    classes=tmp/"classes"
    classes.mkdir()
    cp=[ref,lab.WORK/lab.NF/"neoforge-21.1.228-server.jar"]
    cp.extend(p for p in sorted(lab.LIB.rglob("*.jar")) if not p.name.endswith(("-unpacked.jar","-slim.jar")))
    args=["-proc:none","-encoding","UTF-8","--release","21","-d",classes,"-classpath",
          os.pathsep.join(p.as_posix() for p in cp),*JAVA]
    argfile=tmp/"javac.args"
    argfile.write_text("\n".join('"'+str(a).replace("\\","/")+'"' for a in args),encoding="utf8")
    subprocess.run([lab.BIN/"javac","@"+str(argfile)],check=True)
    mods={}
    for kind in ("time","verify"):
        jar=mods[kind]=tmp/(kind+".jar")
        with zipfile.ZipFile(jar,"w") as z:
            for path in lab.manifest(classes):
                z.writestr(zipfile.ZipInfo(path),(classes/path).read_bytes())
            z.writestr(zipfile.ZipInfo("META-INF/neoforge.mods.toml"),'''modLoader="javafml"
loaderVersion="[4,)"
license="All Rights Reserved"
[[mods]]
modId="line_probe"
version="0.1.0"
displayName="Guard measurement"
[[dependencies.line_probe]]
modId="stone_line"
type="required"
versionRange="[0.1.0,)"
ordering="AFTER"
side="BOTH"
[[mixins]]
config="guard49.mixins.json"
''')
            mixins=["Tick49","Level49"]+(["Count49"] if kind=="verify" else [])
            z.writestr(zipfile.ZipInfo("guard49.mixins.json"),json.dumps({"required":True,"minVersion":"0.8",
                       "package":"research.guard","compatibilityLevel":"JAVA_21","mixins":mixins,
                       "injectors":{"defaultRequire":1}}))
    return mods


def records(path):
    with gzip.open(path,"rt",encoding="utf8") as f:
        return [{k:v if k=="phase" else int(v) for k,v in r.items()} for r in csv.DictReader(f)]


def expected(n,phase,i,length,mode):
    pulse=phase=="feed"
    made=(i>0 and i%16==0) if pulse else i%8==7
    stocked=(i>0 and (i-1)%16>=8) if pulse else True
    reads=(4096 if mode=="A" else n*int(stocked))+n*int(made)
    return n*int(made),n*int(pulse and i%16==0 and i+1<length),reads


def validate(rows,job):
    verify=job[0]=="v"
    i=0
    for phase,n,warm,length in plan(job):
        for step in range(length):
            row=rows[i]
            check(row["phase"]==phase and row["tick"]==60+i and row["t"]==step-warm,"step")
            made,added,reads=expected(n,phase,step,length,job[1])
            check(row["made"]==made==row["attempts"] and row["added"]==added,"production")
            check((row["calls"],row["signals"])==((4096,reads) if verify else (0,0)),
                  f"calls {job} {phase} {step} {row['calls']} {row['signals']} expected {reads}")
            check(0<row["blocks_ns"]<=row["wall_ns"] and row["levels"]>0 and
                  row["cpu1"]>=row["cpu0"]>=0 and row["alloc_B"]>=0 and row["heap_B"]>0 and
                  min(row[k] for k in ("qin","qout","done","saves"))>=0,"timing")
            if i:
                check(row["begin_ns"]>=rows[i-1]["begin_ns"]+rows[i-1]["wall_ns"],"overlap")
            i+=1
    check(i==len(rows),"row count")


def execute(work,source,mods,job,out):
    print("Starting",job,flush=True)
    shutil.copytree(lab.LIB,work/"libraries")
    shutil.copytree(source,work/"world")
    (work/"mods").mkdir()
    for mod in (mods[job[1]],mods["verify" if job[0]=="v" else "time"]):
        shutil.copyfile(mod,work/"mods"/mod.name)
    shutil.copyfile(lab.HOST/"eula.txt",work/"eula.txt")
    (work/"server.properties").write_text(lab.PROPS,encoding="ascii")
    phases=plan(job)
    (work/"plan.csv").write_text("".join(",".join(map(str,p))+"\n" for p in phases),encoding="ascii")
    log=lab.WORK/f"guard49-{job}.log"
    with log.open("wb") as stream:
        rc=subprocess.run([lab.BIN/"java",*lab.FLAGS,"@"+lab.ARGS.as_posix(),"nogui"],cwd=work,
                          stdout=stream,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,timeout=240)
    text=log.read_text(encoding="utf8",errors="replace")
    check(not rc.returncode and text.count("AUDIT49 ")==len(phases)
          and f"DONE49 {sum(p[3] for p in phases)}" in text and "All dimensions are saved" in text
          and "/ERROR]" not in text and "Failed to save" not in text and "Failed to store chunk" not in text,str(log))
    path=out/(job+".csv.gz")
    path.write_bytes(gzip.compress((work/"ticks.csv").read_bytes(),mtime=0))
    validate(records(path),job)


def run(out):
    environment()
    out.mkdir(exist_ok=False,parents=True)
    java=subprocess.check_output([lab.BIN/"java","-version"],text=True,stderr=subprocess.STDOUT)
    ref=json.loads((h.REF/"capacity/environment.json").read_text())
    check(java.split()==ref["java"].split(),"java")
    meta=dict(base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip(),
              java=java,logical=os.cpu_count(),sources=sources(),jobs=JOBS,stages=STAGES,
              verify=VERIFY,flags=lab.FLAGS,properties=lab.PROPS)
    if os.name=="nt":
        meta["hardware"]=subprocess.check_output(["powershell.exe","-NoProfile","-Command",
           "(Get-CimInstance Win32_Processor).Name; (Get-CimInstance Win32_OperatingSystem).TotalVisibleMemorySize;"
           "[Environment]::OSVersion.Version.ToString()"],text=True).splitlines()
    with tempfile.TemporaryDirectory(dir=lab.WORK) as temp:
        tmp=Path(temp)
        source=tmp/"snapshot"
        with zipfile.ZipFile(h.SNAP) as z:
            z.extractall(source)
        check(lab.manifest(source)==ref["snapshot"],"world")
        mods={k:build(tmp,k) for k in "ABD"}
        mods.update(probes(tmp,mods["A"]))
        meta["jars"]={k:lab.digest(j) for k,j in mods.items()}
        check(all(meta["jars"][k]==v for k,v in
              json.loads((EXP/"observe/manifest.json").read_text())["jars"].items()),"content jar")
        for job in JOBS:
            with tempfile.TemporaryDirectory(dir=tmp) as work:
                execute(Path(work),source,mods,job,out)
        check(meta["sources"]==sources(),"driver drift")
    meta["files"]=lab.manifest(out)
    (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="utf8",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
