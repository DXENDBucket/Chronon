"""One server thread, within-process crossover of two CPU classes and the original mask."""
import argparse
import ctypes
import gzip
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
from unittest.mock import patch

import history50_runs as base
from history50_runs import check,lab,host

EXP=lab.ROOT/"experiments/53"
BRIDGE=EXP/"cpu.rs"
JAVA=EXP/"Cpu53.java"
JOBS=[f"x{i}{m}I" for i,order in enumerate(("AB","BA","AB")) for m in order]
ORDERS=(("UHL","ULH"),("HLU","HUL"),("LUH","LHU"))


def topology():
    k=ctypes.WinDLL("kernel32",use_last_error=True)
    f=k.GetSystemCpuSetInformation
    n=ctypes.c_uint32()
    f(None,0,ctypes.byref(n),None,0)
    if not n.value: raise ctypes.WinError(ctypes.get_last_error())
    buf=ctypes.create_string_buffer(n.value)
    if not f(buf,n,ctypes.byref(n),None,0): raise ctypes.WinError(ctypes.get_last_error())
    rows=[]
    offset=0
    while offset<n.value:
        size,kind=struct.unpack_from("<II",buf,offset)
        if size<8 or offset+size>n.value: raise ValueError("size")
        if kind==0:
            g,lp,core,llc,numa,eff,flags=struct.unpack_from("<H6B",buf,offset+12)
            rows.append(dict(group=g,cpu=lp,core=core,llc=llc,numa=numa,eff=eff,flags=flags))
        offset+=size
    return rows


def masks(rows):
    check(len(rows)<63 and all(t["group"]==0 and 0<=t["cpu"]<63 for t in rows),"single CPU group only")
    check(len({t["cpu"] for t in rows})==len(rows),"duplicate cpu")
    # Different LLC domains confound the comparison. Exclude any exclusively allocated CPU.
    domain=max(set(t["llc"] for t in rows),key=lambda k:(sum(x["llc"]==k for x in rows),-k))
    choices=[t for t in rows if t["llc"]==domain and not t["flags"]&2]
    eff=sorted(set(t["eff"] for t in choices))
    check(len(eff)==2,"need two efficiency classes sharing LLC")
    return {name:sum(1<<t["cpu"] for t in choices if t["eff"]==cls)
            for name,cls in zip("LH",eff,strict=True)}


def schedule(job):
    return "U"*224+"".join("U"*64+"".join(c*16 for c in order+order[::-1])
                          for order in ORDERS[int(job[1])])


def transform():
    code=host.JAVA[0].read_text(encoding="utf8")
    for old,new in [
        ('if (age==60) install(server.overworld());','if (age==60) { install(server.overworld()); Cpu53.start(); }'),
        ('queue=server.getPendingTasksCount();','Cpu53.before(age);\n        queue=server.getPendingTasksCount();'),
        ('long stop=bean.getCurrentThreadCpuTime();','long stop=bean.getCurrentThreadCpuTime();\n        Cpu53.after(age);'),
        ('Files.writeString(Path.of("ticks.csv"),log);','Cpu53.finish();\n                Files.writeString(Path.of("ticks.csv"),log);')
    ]:
        check(code.count(old)==1,"instrumentation drift")
        code=code.replace(old,new)
    return code


def sources():
    return base.sources() | {p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                             for p in (Path(__file__),JAVA,BRIDGE)}


def build(tmp,reference):
    diag=tmp/"diagnostic"
    diag.mkdir()
    code=diag/"Bench49.java"
    code.write_text(transform(),encoding="utf8",newline="\n")
    with patch.object(host,"JAVA",[code,host.JAVA[1],JAVA]):
        probe=host.probes(diag,reference)["time"]
    native=diag/"cpu.dll"
    subprocess.run(["rustc","--edition=2021","--crate-type=cdylib","-O","-C","panic=abort",
                    BRIDGE,"-o",native],cwd=diag,check=True)
    return probe,native,lab.digest(code)


def run(out):
    check(os.name=="nt" and struct.calcsize("P")==8,"Windows x64")
    meta=base.config(JOBS)
    meta["sources"]=sources()
    meta["cpus"]=topology()
    m=meta["masks"]=masks(meta["cpus"])
    meta["rustc"]=subprocess.check_output(["rustc","-Vv"],text=True).splitlines()
    meta["original"]={}
    meta["warnings"]={}
    meta["patterns"]=ORDERS
    out.mkdir(exist_ok=False,parents=True)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as temp:
        tmp=Path(temp)
        source,jars=base.setup(tmp)
        jars["time"],native,meta["generated"]=build(tmp,jars["A"])
        meta["jars"]={k:lab.digest(v) for k,v in jars.items()}
        meta["dll"]=lab.digest(native)
        for job in JOBS:
            with tempfile.TemporaryDirectory(dir=tmp) as folder:
                work=Path(folder)
                shutil.copyfile(native,work/"cpu.dll")
                (work/"cpu.txt").write_text(f"{m['H']}\n{m['L']}\n{schedule(job)}\n",encoding="ascii")
                meta["warnings"][job]=base.execute(work,source,jars,job,out)
                meta["original"][job]=int((work/"original.txt").read_text())
                raw=(work/"cpu.csv").read_bytes()
                (out/(job+"-cpu.csv.gz")).write_bytes(gzip.compress(raw,mtime=0))
    base.finish(meta,out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
