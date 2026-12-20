"""Retain the seven input records without distributing the donor region files."""
import argparse
import json
from pathlib import Path

import entity_nbt as nbt
from visit255_runs import lab,base


def unpack(blob,x):
    tags=nbt.compound(nbt.decode(blob))
    def number(key):
        return int.from_bytes(tags[key][1],"big",signed=True)
    base.check((number(b"xPos"),number(b"zPos"))==(x,0),"donor location")
    return dict(x=x,status=tags[b"Status"][1].decode("ascii"),last=number(b"LastUpdate"),
                inhabited=number(b"InhabitedTime"),record_B=len(blob))


def retain(root,source):
    manifest=json.loads((root/"runs/0FM-terrain.json").read_text())
    base.check(lab.manifest(source)==manifest,"unverified region")
    folder=root/"centres"
    folder.mkdir()
    for i in range(1,8):
        record=nbt.region((source/f"r.{i}.0.mca").read_bytes())[0]
        (folder/f"{i}.bin").write_bytes(record)
    (folder/"manifest.json").write_text(json.dumps(lab.manifest(folder),sort_keys=True,indent=2)+"\n",
                                         encoding="ascii",newline="\n")


def verify(root):
    folder=root/"centres"
    seen=lab.manifest(folder)
    del seen["manifest.json"]
    base.check(json.loads((folder/"manifest.json").read_text())==seen and len(seen)==7,"donor slices")
    for i in range(1,8):
        row=unpack((folder/f"{i}.bin").read_bytes(),32*i)
        base.check(row["status"]=="minecraft:full","incomplete donor")
        yield row


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    parser.add_argument("source",type=Path)
    args=parser.parse_args()
    retain(args.root,args.source)
    for row in verify(args.root):print(row)
