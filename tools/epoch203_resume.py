"""Finish the evidence offline after the sprint's first placement probe timed out.

Only for the retained disposable fixture from epoch203_runs. Never launch the game,
resend the click or synthesize a successful placement response.
"""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

import epoch203_runs as d
from epoch203_runs import check,lab,v,p
from epoch203_report import physical,timing,verify_log,replay


def recover_history(work,out):
    base=work/"sprint"
    home=base/"home"
    store=base/"store"
    folder=store/lab.digest(home/"install.json")
    key=v.head(folder)
    stats=[]
    keys={}
    players={}
    # Reopen the exact four committed backups. Verify the backup rotations
    # raw -> held -> barrel, then read the fifth version (natural) from the
    # previous player save retained by the final forced flush.
    with tempfile.TemporaryDirectory(dir=work) as t:
        tmp=Path(t)
        staged=tmp/"staged"
        staged.mkdir()
        for stage in ("player","barrel","held","raw"):
            meta=v.checked_copy(folder,key)
            keys[stage]=key
            world=staged/stage
            v.recover(folder,world,key)
            players[stage]=d.player(world)
            d.old.build.legacy.shared.snapshot(world,tmp,stage)
            for ext in (".dat",".bin"):
                check((tmp/(stage+ext)).read_bytes()==(out/(stage+ext)).read_bytes(),"different checkpoint")
            refs=[r for row in meta["refs"].values() for r in row]
            stats.append(dict(stage=stage,logical_B=sum(r[2] for r in refs),
                         inherited_B=sum(n for who,_,n,_ in refs if who),files=len(meta["files"]),
                         manifest_B=(folder/key/"manifest").stat().st_size,pack_B=(folder/key/"pack").stat().st_size))
            key=meta["prev"]
        check(key is None,"history")
        current,=(staged/"raw/playerdata").glob("*.dat")
        name=current.relative_to(staged/"raw")
        prior=name.with_suffix(".dat_old")
        for prev,next_stage in (("raw","held"),("held","barrel")):
            check(lab.digest(staged/prev/name)==lab.digest(staged/next_stage/prior),"player rotation")
        old=staged/"player"/prior
        check(lab.digest(old) not in (lab.digest(staged/"barrel"/name),lab.digest(staged/"player"/name)),
              "ambiguous natural version")
        (staged/"natural/playerdata").mkdir(parents=True)
        shutil.copyfile(old,staged/"natural"/name)
        players["natural"]=d.player(staged/"natural")
        # Verify the published player generation is the one actually cold-started.
        # Repeat both fault injections against a private copy of the store.
        with d.vault.controller() as tool:
            tool.rt.recover(home,tmp/"home")
        b=d.Backup(tmp/"home",tmp)
        b.keys=keys
        shutil.copytree(folder,b.folder)
        for stage in ("raw","player"):
            shutil.copytree(staged/stage,b.root/stage)
        restored=b.restore()
        check(v.inspect(restored/"world")==v.inspect(staged/"player"),"different replay")
        copies=(base/"cold/checkpoints").iterdir()
        check(any(v.inspect(f)==v.inspect(staged/"player") for f in copies),"wrong original cold boot")
    return players,stats[::-1]


def finish(work,root):
    work=work.resolve()
    check(work.parent==lab.WORK.resolve() and work.name.startswith("epoch203-"),"test fixture only")
    initial=json.loads((root/"normal/meta.json").read_bytes())
    port=initial["port"]
    base=work/"sprint"
    home=base/"cold"
    out=root/"sprint"
    check(not (out/"meta.json").exists(),"already complete")
    check(initial["sources"]==d.sources() and initial["observer"]==lab.digest(work/"observer.jar") and
          initial["seed"]==lab.digest(work/"seed/sealed.json"),"different experiment")
    with d.vault.controller() as tool:
        for folder in (base/"home",home):
            check(tool.verified(folder)["files"]==initial["install"],"installation")
            tool.rt.checked(folder,True)
    cold=p.Live(home,port,"cold")
    text=cold.read()
    check("VERIFIED_REJOIN" in text and "VERIFIED_PLACED" not in text and "LIVE_SYNC_3_" in text and
          "All dimensions are saved" in text and "Failed to save" not in text,"not a late confirmation")
    timing(out,"sprint")
    replay(verify_log(out,"play","sprint",port),"play")
    players,stats=recover_history(work,out)
    d.archive(cold,out,"cold")
    players["cold"]=d.project(home/"world",out,"cold")
    physical(out,"cold")
    meta=initial|dict(mode="sprint",players=players,stats=stats,files=lab.manifest(out),
                      base=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),
                      late=True,continuation=lab.digest(Path(__file__)))
    (out/"meta.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="utf8",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work",type=Path)
    parser.add_argument("root",type=Path)
    args=parser.parse_args()
    finish(args.work,args.root)
