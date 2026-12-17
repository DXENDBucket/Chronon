"""Run real, metered multi-stack inputs with natural G1 and asynchronous chunk write witnesses."""
import argparse
import gzip
import hashlib
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from unittest.mock import patch

import unit106_runs as base
from unit106_runs import lab,ref,h,f,check
import stack81_runs as high

EXP=lab.ROOT/"experiments/107"
JAVA=[EXP/"Chunks107.java",EXP/"Writes107.java"]
JOBS={"0A107C":(61440,2,5)}
FLAGS=[*lab.FLAGS,"-Xlog:gc=info:file=gc.log:uptimenanos"]
original=base.bench


def sources():
    return base.sources() | {p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                             for p in (Path(__file__),*JAVA,Path(high.__file__))}


def plan(config):
    n,stacks,floor=config
    check(n%1024==0 and 1024<=n<=77824 and 1<=stacks<=27 and
          floor in (5,-58) and floor+5*(n//1024-1)<=317,"layout")
    return ("refill",n,121,512*stacks+9)


def bench(config,template=original):
    n,stacks,floor=config
    end=512*stacks
    source="\n".join(line for line in template("C").split("\n") if "Switch91." not in line)
    return ref.replace(source,[
        ("N=64512",f"N={n}"),("5+5*(i/1024)",f"{floor}+5*(i/1024)"),
        ("int expected=64;",f"int expected={stacks};"),
        ("selected(i) && slot==0","selected(i) && slot<expected"),
        ("s.getCount()==expected","s.getCount()==64"),
        ("if (selected(i)) out[i].setItem(0,ItemStack.EMPTY);",""),
        ("epoch=System.nanoTime();","epoch=System.nanoTime(); Writes107.start(level);"),
        ("active=true;","Writes107.ns=0; Writes107.encoded=0; active=true;"),
        ("if (feed() && step%16==0 && step+1<phase.length)",f"if (step>0 && step%512==0 && step<{end})"),
        ("in[i].setItem(0,new ItemStack(Items.COBBLESTONE));","in[i].setItem(0,new ItemStack(Items.COBBLESTONE,64));"),
        ("added++;","added+=64;"),
        ("reused\\n","reused,encodes,encode_ns,issued,completed,failed\\n"),
        ("Era105.Stats.reads}","Era105.Stats.reads,Writes107.encoded,Writes107.ns,Writes107.issued,Writes107.done.get(),Writes107.failed.get()}"),
        ('Files.writeString(Path.of("ticks.csv"),log);','Writes107.finish(); Files.writeString(Path.of("ticks.csv"),log);')])


def build(tmp,a,code):
    jar=ref.jar

    def include(folder,mod,java,mixins):
        return jar(folder,mod,[*java,*JAVA],[*mixins,"Chunks107"])

    with patch.object(ref,"jar",include),patch.object(base,"bench",lambda arm:code):
        return base.build(tmp,a,"C")


def annotate(rows,config):
    n,stacks,floor=config
    _,_,warm,length=plan(config)
    end=stacks*512
    order=base.prev.ordinary.s.order if floor==5 else high.order
    check(len(rows)==length,"length")
    for k,r in enumerate(rows):
        due=int(k>=16 and k%8==0)
        added=64*n*int(k>0 and k<end and k%512==0)
        check((r["tick"],r["t"],r["phase"])==(k+60,k-warm,"refill"),"time")
        check(r["attempts"]==r["made"]==n*due and r["order"]==order(n*due) and r["added"]==added,"production")
        check(r["reused"]==3*r["made"],"bound reads")
        check(r["levels"]==(3 if k<241 else 1) and r["wall_ns"]>=r["blocks_ns"]>0 and
              min(r[key] for key in ("cpu0","begin_ns","heap_B","alloc_B","qin","qout","done",
                                     "saves","encodes","encode_ns","completed"))>=0 and
              r["cpu1"]>=r["cpu0"] and r["issued"]>=r["completed"] and r["failed"]==0,"clocks")
        if k:
            p=rows[k-1]
            check(r["begin_ns"]>=p["begin_ns"]+p["wall_ns"] and
                  r["issued"]>=p["issued"] and r["completed"]>=p["completed"],"monotonic")
        check(r["signals"]==r["calls"]==0 and r["label"]==ord("C") and r["mode"]==1,"authorization")
        phase=k%8 if 8<k<end else 0
        check(r["bulk"]==phase and r["turns"]==(0 if phase else 2*n),"shared phase")
        first=int(k%8==0 and k<end)
        push=int(k%8==0 and 8<=k<=end)
        success=int(k%8==0 and k<=end)
        check(r["fast"]==n*first*push and r["empty"]==n*int(k in (end,end+8)),"transfers")
        check(r["hits"]==(0 if phase else n*(1+due)) and r["store"]==2*n*due and
              r["skipped"]==(0 if phase else n*(int(k>=9)+3*push+due)),"progress")
        check(r["pipe"]==n*(first+success) and r["raw"]==n*2*first+added//64,"transit")
        check(r["dirty"]==(16 if phase else sum(r[t] for t in ("pipe","raw","skipped","store"))) and
              0<=r["writes"]<=min(16,r["dirty"]),"dirty")
        pending=n*(64*min(stacks,1+k//512)-max(0,k//8-1))
        yield dict(r,step=k,size=n,pending=pending)


def execute(tmp,source,a,probe,job,config,out):
    with tempfile.TemporaryDirectory(dir=tmp) as folder:
        work=Path(folder)
        shutil.copytree(lab.LIB,work/"libraries")
        shutil.copytree(source,work/"world")
        (work/"mods").mkdir()
        for jar in (a,probe):
            shutil.copyfile(jar,work/"mods"/jar.name)
        shutil.copyfile(lab.HOST/"eula.txt",work/"eula.txt")
        (work/"server.properties").write_text(lab.PROPS,encoding="ascii")
        args=plan(config)
        (work/"plan.csv").write_text(",".join(map(str,args))+"\n",encoding="ascii")
        log=lab.WORK/f"guard49-{job}.log"
        print("Starting",job,args,flush=True)
        with log.open("wb") as stream:
            rc=subprocess.run([lab.BIN/"java",*FLAGS,"@"+lab.ARGS.as_posix(),"nogui"],cwd=work,stdout=stream,
                              stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,timeout=240+args[-1]//6)
        text=log.read_text(encoding="utf8",errors="replace")
        check(not rc.returncode and text.count("AUDIT49 ")==1 and f"DONE49 {args[-1]}" in text
              and "All dimensions are saved" in text and not any(s in text for s in
              ("/ERROR]","Failed to save","Failed to store chunk")),str(log))
        for name in ("ticks","clock","encode"):
            (out/f"{job}-{name}.csv.gz").write_bytes(gzip.compress((work/(name+".csv")).read_bytes(),mtime=0))
        gc=(work/"gc.log").read_text(encoding="utf8").splitlines()
        pauses=[s for s in gc if " Pause " in s]
        check(pauses and all(re.fullmatch(r"\[\d+ns\] GC\(\d+\) Pause [\w ().,>:\-/]+ [\d.]+ms",s)
                             for s in pauses),"unexpected GC format")
        (out/f"{job}-gc.txt").write_text("\n".join(pauses)+"\n",encoding="utf8",newline="\n")
        return dict(costs=base.costs(job),warnings=re.findall(r"Running (\d+)ms or (\d+) ticks behind",text))


def collect(out,jobs,src,generate=bench,compile_jar=build):
    meta=f.base.config(list(jobs))
    codes={j:generate(c) for j,c in jobs.items()}
    meta.update(sources=src,flags=FLAGS,generated={j:hashlib.sha256(code.encode()).hexdigest() for j,code in codes.items()},
                plans=jobs,extra={},jars={})
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as folder:
        tmp=Path(folder)
        source,old=f.base.setup(tmp)
        a=old["A"]
        meta["jars"]["A"]=lab.digest(a)
        for j,c in jobs.items():
            path=tmp/j
            path.mkdir()
            probe=compile_jar(path,a,codes[j])
            meta["jars"][j]=lab.digest(probe)
            with patch.object(f,"SIZES",(c[0],)):
                meta["extra"][j]=execute(tmp,source,a,probe,j,c,out)
            list(annotate(h.host.records(out/f"{j}-ticks.csv.gz"),c))
    f.base.finish(meta,out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    collect(parser.parse_args().output,JOBS,sources())
