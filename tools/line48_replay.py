"""Launch a trusted Stone Line build in the isolated fixture and verify a fresh trace."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile

import line48_report as replay
from line48_runs import EXP, SNAP, REF, TEST, check, compile_jar, execute, lab


def run(jar,out,case):
    root=EXP/"runs"
    replay.provenance(root)
    check(jar.is_file() and jar.suffix==".jar","expected a locally built mod jar")
    check("eula=true" in (lab.HOST/"eula.txt").read_text().splitlines(),"existing EULA acceptance required")
    check(lab.manifest(lab.LIB)==json.loads((REF/"capacity/environment.json").read_text())["libraries"],"libraries")
    out.mkdir(exist_ok=False,parents=True)
    start,end,seed=(1,64,SNAP) if case=="continuous" else (37,64,root/"checkpoint.zip")
    with tempfile.TemporaryDirectory(dir=lab.WORK) as folder:
        tmp=Path(folder)
        # Freeze the adapter against the reference ABI, independent of the supplied build.
        ref=compile_jar(tmp/"reference","reference")
        probe=compile_jar(tmp/"probe","probe",ref)
        candidate=tmp/"stone-line.jar"
        shutil.copyfile(jar,candidate)
        label="candidate-"+case
        instance=tmp/"instance"
        instance.mkdir()
        execute(instance,candidate,probe,seed,start,end,label,out)
        provenance=dict(candidate=lab.digest(candidate),probe=lab.digest(probe),driver=lab.digest(TEST),
                        world=lab.digest(seed),case=case,start=start,end=end)
    raw=out/(label+".csv")
    observed=replay.trace(raw)
    expected=replay.select(replay.model(replay.commands()),start,end)
    first=replay.divergence(expected,observed)
    result=dict(**provenance,rows=len(observed),first=first,ok=first is None,sha256=lab.digest(raw))
    (out/"verdict.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf8",newline="\n")
    print(json.dumps(result))
    return int(first is not None)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("jar",type=Path)
    p.add_argument("out",type=Path)
    p.add_argument("--case",choices=("continuous","resumed"),default="resumed")
    args=p.parse_args()
    raise SystemExit(run(args.jar,args.out,args.case))
