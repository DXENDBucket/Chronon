"""Start Demo 5 from a reconstructed second generation containing an actual player's interactions."""
import argparse
import json
from pathlib import Path
import shutil
from unittest.mock import patch

import industrial188_runs as foundry
from industrial188_runs import lab,check
import restore191 as cold
from restore191 import rt,v


def sources():
    return {p.relative_to(lab.ROOT).as_posix():lab.digest(p)
            for p in (Path(__file__),Path(cold.__file__),Path(v.__file__))}


def run(out,mc,jar,version,port):
    play,save=foundry.play,foundry.save
    tested=[]
    events=[]

    def capture(home,name):
        root=home.parent/"store"
        key=cold.backup(home,root)
        folder=root/rt.digest(home/"install.json")
        raw=v.read(folder,key)
        player=any(k.startswith("playerdata/") and k.endswith(".dat") for k in raw["files"])
        refs=[r for row in raw["refs"].values() for r in row]
        logical=sum(n for _,_,n,_ in refs)
        size=(folder/key/"pack").stat().st_size
        manifest=(folder/key/"manifest").stat().st_size
        inherited=sum(n for owner,_,n,_ in refs if owner)
        check(raw["method"]=="span" and (not tested or inherited>0),"base generation")
        check(raw["prev"]==(tested[-1][0] if tested else None),"lineage")
        tested.append((key,raw["files"]))
        events.append(dict(stage=name,logical_B=logical,pack_B=size,manifest_B=manifest,
                           inherited_B=inherited,files=len(raw["files"]),player=int(player)))
        return key

    def start(home,*args):
        capture(home,"seed")
        return play(home,*args)

    def after_stop(s,dest,j):
        save(s,dest,j)
        if j in ("play","resume"): capture(s.home,j)

    original=foundry.recover
    def resume(home,dest,port):
        base=home.parent
        store=base/"store"
        key,expected=tested[1]
        folder=store/rt.digest(home/"install.json")
        # A partial vault with only the newest pack. The complete clean world
        # and the previous full copy are still available, but must not be used.
        partial=base/"incomplete"
        dst=partial/folder.name/key
        dst.parent.mkdir(parents=True)
        shutil.copytree(folder/key,dst)
        try:
            cold.restore(home,partial,base/"invalid",key)
        except FileNotFoundError as err:
            check(tested[0][0] in str(err) and not (base/"invalid").exists(),"wrong failure")
        else:
            raise ValueError("mixed mechanisms")
        clone=cold.restore(home,store,base/"incremental",key)
        check(rt.inventory(clone/"world")==expected and any(k.startswith("playerdata/") for k in expected),
              "player or world missing")
        original(clone,dest,port)
        # The tip now points at the post-delivery generation. An explicit
        # historical restore must still reproduce the earlier pending item.
        check(v.head(folder)==tested[2][0],"unexpected latest generation")
        earlier=cold.restore(home,store,base/"earlier",key)
        check(rt.inventory(earlier/"world")==expected!=tested[2][1],"wrong restored cut")

    with patch.multiple(foundry,play=start,save=after_stop,recover=resume):
        foundry.run(out,mc,jar,version,port)
    path=out/"manifest.json"
    raw=json.loads(path.read_bytes())
    raw["vault"]=dict(sources=sources(),stages=events,refused_missing=True,
                      booted_play=True,verified_earlier=True)
    path.write_text(json.dumps(raw,indent=2)+"\n",encoding="utf8",newline="\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("output","minecraft","client","version"):
        p.add_argument(name,type=Path)
    p.add_argument("--port",type=int,default=25579)
    args=p.parse_args()
    run(args.output,args.minecraft,args.client,args.version,args.port)
