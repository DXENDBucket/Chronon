"""Replay real #203 cuts on an offline host. Exercise process termination in private directories."""
import argparse
import csv
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile

import epoch210 as e

ROOT=Path(__file__).resolve().parents[1]
EVIDENCE=ROOT/"experiments/203/runs"
TRUSTED=("raw","held","barrel","player","cold")
MODES=("normal","sprint")
EXIT=86


def fingerprint():
    paths=[Path(__file__),Path(e.__file__),ROOT/"tools/epoch203_report.py"]
    paths.extend(EVIDENCE/m/"meta.json" for m in MODES)
    return {p.relative_to(ROOT).as_posix():e.digest(p.read_bytes()).hex() for p in paths}


def stream(mode):
    return e.digest(("epoch210/pages=v1/"+mode).encode())[:16]


def observations(mode):
    import epoch203_report as prior
    base=EVIDENCE/mode
    meta,tables=prior.analyze(base,mode)
    # The only player data in the public archive is a pair of item counts.
    # Retain actual frame bytes and native storage including CRC, layouts and unrelated blocks.
    archive={s:((base/(s+".dat")).read_bytes(),(base/(s+".bin")).read_bytes(),bytes(meta["players"][s]))
             for s in (*TRUSTED,"natural")}
    return archive,tables


def changes(old,new):
    return [(i,y) for i,y in enumerate(new) if old is None or y!=old[i]]


def actions(plan):
    return [*(f"blob_{i}" for i in range(len(plan.blobs))),"verified","witness_staged","published","reply"]


def worker():
    msg=json.loads(sys.stdin.buffer.read())
    work=Path(msg["work"]).resolve()
    e.require(work.parent==(ROOT/".local").resolve() and work.name.startswith("epoch210-"),"private test only")
    db=e.Directory(work)
    receipt=e.Receipt.parse(db.token())
    writes=[(i,bytes.fromhex(v)) for i,v in msg["writes"]]
    plan=e.prepare(db,receipt.stream,3,receipt,writes)
    def crash(point):
        if point==msg["point"]:
            os._exit(EXIT)  # No Python teardown, no explicit flush beyond normal close.
    e.commit(db,plan,crash)
    e.require(msg["point"]=="reply","missed termination")
    print("ACK")


def execute(base,mode,archive,stage,point):
    before=TRUSTED.index(stage)
    with tempfile.TemporaryDirectory(dir=base,prefix="epoch210-") as temp:
        db=e.Directory(temp)
        sid=stream(mode)
        receipt=None
        old=None
        for previous in TRUSTED[:before]:
            next_pages=archive[previous]
            seed=e.prepare(db,sid,3,receipt,changes(old,next_pages))
            e.commit(db,seed)
            receipt=seed.after
            old=next_pages
        writes=changes(old,archive[stage])
        plan=e.prepare(db,sid,3,receipt,writes)
        request=dict(work=temp,point=point,writes=[(i,v.hex()) for i,v in writes])
        child=subprocess.run([sys.executable,"-S","-X","utf8",__file__,"--worker"],
                input=json.dumps(request),capture_output=True,text=True,timeout=20)
        e.require(child.returncode==(0 if point=="reply" else EXIT) and
                  child.stdout.strip()==("ACK" if point=="reply" else "") and not child.stderr,
                  "failed writer: "+child.stderr[:300])
        # New reader, no in-process pointers from the writer.
        db=e.Directory(temp)
        seen,pages=e.recover(db,sid)
        published=point in ("published","reply")
        expected=stage if published else TRUSTED[before-1]
        e.require(pages==archive[expected] and seen==(plan.after if published else receipt),"torn view")
        result=e.commit(db,plan)
        e.require(result==("already" if published else "committed") and
                  e.recover(e.Directory(temp),sid,plan.after)[1]==archive[stage],"ambiguous reply")
        return dict(mode=mode,stage=stage,interrupted_after=point,exit=child.returncode,
                    reply=int(point=="reply"),recovered=expected,retry=result,final=stage)


def history(mode,archive):
    db=e.Memory()
    old=None
    receipt=None
    for stage in TRUSTED:
        plan=e.prepare(db,stream(mode),3,receipt,changes(old,archive[stage]))
        e.commit(db,plan)
        receipt=plan.after
        old=archive[stage]
        e.require(e.recover(db,stream(mode),receipt)[1]==old,"history")
        yield stage,plan,db


def collect(out):
    out.mkdir(parents=True)
    (ROOT/".local").mkdir(exist_ok=True)
    rows=[]
    for mode in MODES:
        archive,_=observations(mode)
        for stage,plan,_ in history(mode,archive):
            if stage=="raw": continue
            for point in actions(plan):
                rows.append(execute(ROOT/".local",mode,archive,stage,point))
    with (out/"process.csv").open("w",encoding="ascii",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    m=dict(base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),
           python=platform.python_version(),platform=platform.platform(),sources=fingerprint(),
           process=e.digest((out/"process.csv").read_bytes()).hex())
    (out/"manifest.json").write_text(json.dumps(m,indent=2)+"\n",encoding="utf8",newline="\n")
    print(len(rows),"process outcomes")


if __name__=="__main__":
    if sys.argv[1:]==["--worker"]:
        worker()
    else:
        cli=argparse.ArgumentParser(description=__doc__)
        cli.add_argument("out",type=Path)
        collect(cli.parse_args().out)
