"""Store losslessly decoded binary evidence in XZ while preserving the original run manifest."""
import argparse
import gzip
import hashlib
import json
import lzma
from pathlib import Path
import shutil

from host43_runs import lab
from deadline_report import require


def pack(src,dest):
    original=json.loads((src/"manifest.json").read_text())["files"]
    require(all(lab.digest(src/k)==v for k,v in original.items()),"raw capture changed")
    dest.mkdir(parents=True,exist_ok=False)
    shutil.copyfile(src/"manifest.json",dest/"manifest.json")
    members={}
    for name,sha in original.items():
        path=dest/name
        path.parent.mkdir(exist_ok=True)
        if path.suffix!=".gz":
            shutil.copyfile(src/name,path)
            continue
        raw=gzip.decompress((src/name).read_bytes())
        out=path.with_suffix(".xz")
        out.write_bytes(lzma.compress(raw,preset=1))
        require(lzma.decompress(out.read_bytes())==raw,"XZ round trip")
        members[name]=dict(gzip=sha,raw=hashlib.sha256(raw).hexdigest(),xz=lab.digest(out))
    (dest/"compression.json").write_text(json.dumps(members,indent=2)+"\n",newline="\n")


def check(folder,original):
    archive=folder/"compression.json"
    if not archive.exists():
        require(all(lab.digest(folder/k)==v for k,v in original.items()),"raw capture")
        return
    members=json.loads(archive.read_text())
    require(set(members)=={k for k in original if k.endswith(".gz")},"archive coverage")
    for name,sha in original.items():
        if name in members:
            path=(folder/name).with_suffix(".xz")
            raw=hashlib.sha256(lzma.decompress(path.read_bytes())).hexdigest()
            require(members[name]==dict(gzip=sha,raw=raw,xz=lab.digest(path)),"archive digest")
        else:
            require(lab.digest(folder/name)==sha,"raw table")


def binary(folder,stem):
    if (folder.parent/"compression.json").exists():
        return lzma.open(folder/(stem+".xz"))
    return gzip.open(folder/(stem+".gz"))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("capture",type=Path)
    p.add_argument("destination",type=Path)
    args=p.parse_args()
    pack(args.capture,args.destination)
