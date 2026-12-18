"""Compare sealed backup methods offline. Export only aggregate sizes, counts and timings."""
import argparse
import csv
import json
from pathlib import Path
import platform
import sys
import tempfile
import time

import vault190 as v

ROOT=Path(__file__).resolve().parents[1]
PUBLIC=ROOT/"experiments/181/runs"
STEPS=("play","resume","interrupted")
ARMS=("copy","file","span","sector","extent")
ORDERS=tuple(ARMS[i:]+ARMS[:i] for i in range(len(ARMS)))


def sources():
    code=[Path(v.__file__),Path(__file__)]
    return [v.sha(p.read_bytes()) for p in code+[PUBLIC/(name+suffix)
            for name in STEPS for suffix in (".bin",".dat")]]


def write(path,rows):
    with path.open("w",encoding="ascii",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def fixture(root):
    """Public cuts + fabricated neighbours and player. The result is not a playable map."""
    from hashlib import shake_256
    worlds=[]
    for i,cut in enumerate(STEPS):
        world=root/str(i)
        for name in ("region","data","playerdata","empty"):
            (world/name).mkdir(parents=True)
        data=(PUBLIC/(cut+".bin")).read_bytes()
        v.require(0<len(data)<=4096,"fixture size")
        stable=shake_256(b"steady" if i<2 else b"dense").digest(255*4096)
        (world/"region/r.0.0.mca").write_bytes(data.ljust(4096,b"\0")+stable)
        (world/"data/ledger.dat").write_bytes((PUBLIC/(cut+".dat")).read_bytes())
        (world/"playerdata/dummy").write_bytes(bytes([i,3-i]))
        (world/"level.dat").write_bytes(b"fixed")
        if not i:
            (world/"region/removable.mcc").write_bytes(b"remove")
        worlds.append(world)
    return worlds


def real(home):
    last,pinned=v.sealed(home)
    v.require(v.inspect(last)[0]==pinned,"latest seal mismatch")
    older=[p for p in last.parent.iterdir() if p!=last and p.is_dir()]
    v.require(len(older)==1,"expected two original isolated checkpoints")
    return [older[0],last]


def sample(work,case,rep,method,worlds):
    rows=[]
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        vault=Path(tmp)/"vault"
        keys=[]
        expected=[v.inspect(w) for w in worlds]
        for i,world in enumerate(worlds):
            start=time.perf_counter_ns()
            cpu=time.process_time_ns()
            key=v.snapshot(world,vault,method,expected[i][0])
            elapsed=time.perf_counter_ns()-start
            spent=time.process_time_ns()-cpu
            keys.append(key)
            v.require(v.head(vault)==key,"publish")
            receipt=v.read(vault,key)
            folder=vault/key
            files=expected[i][0]
            total=sum((world/f).stat().st_size for f in files)
            region=sum((world/f).stat().st_size for f in files if f.endswith(".mca"))
            refs=[ref for recipe in receipt["refs"].values() for ref in recipe]
            stored=total if method=="copy" else (folder/"pack").stat().st_size
            rows.append(dict(scene=case,rep=rep,method=method,step=i,files=len(files),
                         dirs=len(expected[i][1]),logical_B=total,region_B=region,
                         manifest_B=(folder/"manifest").stat().st_size,stored_B=stored,
                         inherited_B=sum(n for owner,_,n,_ in refs if owner),refs=len(refs),
                         save_ns=elapsed,save_cpu_ns=spent))
        # Restore even the oldest generation after all updates have been published.
        for i,key in reversed(list(enumerate(keys))):
            target=Path(tmp)/("restore"+str(i))
            start=time.perf_counter_ns()
            cpu=time.process_time_ns()
            restored=v.recover(vault,target,None if i==len(keys)-1 else key)
            elapsed=time.perf_counter_ns()-start
            spent=time.process_time_ns()-cpu
            v.require(restored==key and v.inspect(target)==expected[i],"round trip")
            rows[i].update(restore_ns=elapsed,restore_cpu_ns=spent,verified=1)
        total=sum(p.stat().st_size for p in vault.rglob("*") if p.is_file())
        v.require(total==64+sum(r["manifest_B"]+r["stored_B"] for r in rows),"unaccounted storage")
    return rows


def glitches(work,worlds):
    """All damage is confined to a throwaway synthetic vault."""
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        folder=Path(tmp)
        vault=folder/"vault"
        first,second=worlds[:2]
        initial=v.snapshot(first,vault,"sector")
        rows=[]
        for stop in ("payload","manifest","publish"):
            def cut(point):
                if point==stop:
                    raise InterruptedError(point)
            try:
                v.snapshot(second,vault,"sector",hook=cut)
            except InterruptedError:
                pass
            else:
                raise AssertionError("incomplete injection")
            target=folder/stop
            v.require(v.recover(vault,target)==initial and v.inspect(target)==v.inspect(first),"old generation")
            rows.append(dict(fault=stop,prior=1,rejected=0,exact=1))
        current=v.snapshot(second,vault,"sector")
        target=folder/"clean"
        v.require(v.recover(vault,target)==current and v.inspect(target)==v.inspect(second),"retry")
        rows.append(dict(fault="retry",prior=0,rejected=0,exact=1))
        meta=v.read(vault,current)
        def attempt(name):
            dest=folder/name
            try:
                v.recover(vault,dest)
            except (ValueError,FileNotFoundError):
                v.require(not dest.exists(),"partial restore escaped")
                rows.append(dict(fault=name,prior=0,rejected=1,exact=0))
            else:
                raise AssertionError("accepted corrupt restore")
        for generation in (initial,current):
            path=vault/generation/"pack"
            temporary=path.with_suffix(".hold")
            path.rename(temporary)
            attempt("missing_"+("base" if generation==initial else "current"))
            temporary.rename(path)
        # The third valid ledger has exactly the same length as the second. No size check can catch it.
        for role,name in (("player","playerdata/dummy"),("region","region/r.0.0.mca"),("ledger","data/ledger.dat")):
            owner,start,n,_=meta["refs"][name][0]
            v.require(not owner,"expected distinct content")
            path=vault/current/"pack"
            original=path.read_bytes()
            replacement=((worlds[2] if role=="ledger" else first)/name).read_bytes()[:n]
            v.require(len(replacement)==n,"different size")
            path.write_bytes(original[:start]+replacement+original[start+n:])
            attempt("mixed_"+role)
            path.write_bytes(original)
        path=vault/current/"manifest"
        previous=path.read_bytes()
        path.write_bytes((vault/initial/"manifest").read_bytes())
        attempt("mixed_manifest")
        path.write_bytes(previous)
        v.require(v.checked_copy(vault,current)==meta,"original changed")
        return rows


def run(out,home):
    out.mkdir(parents=True,exist_ok=False)
    rows=[]
    with tempfile.TemporaryDirectory() as tmp:
        work=Path(tmp)
        synthetic=fixture(work)
        scenarios={"fixture":synthetic}
        if home is not None:
            scenarios["sealed"]=real(home)
        for case,worlds in scenarios.items():
            for method in ORDERS[0]:
                sample(work,case,-1,method,worlds)
            for rep,order in enumerate(ORDERS):
                for method in order:
                    rows.extend(sample(work,case,rep,method,worlds))
        write(out/"samples.csv",rows)
        write(out/"faults.csv",glitches(work,synthetic))
    meta=dict(sources=sources(),python=sys.version.split()[0],os=platform.system(),release=platform.release(),
              cases=list(scenarios),files=[v.sha((out/f).read_bytes()) for f in ("samples.csv","faults.csv")])
    (out/"summary.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="ascii",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    parser.add_argument("--home",type=Path,help="optional local Demo 4 with exactly two sealed checkpoints")
    args=parser.parse_args()
    run(args.output,args.home)
