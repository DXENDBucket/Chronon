"""Decode the selected experiment 18 checkpoints. Requires nbtlib 2.0.4."""
import argparse
import csv
import hashlib
import io
from pathlib import Path
import zipfile
import zlib

import nbtlib
from deadline_report import require, write
from natural_saves import EXP


def chunks(data,hashes=None):
    result={}
    for x in range(208,216):
        for z in range(208,212):
            header=4*((x&31)+32*(z&31))
            start=int.from_bytes(data[header:header+3],"big")*4096
            n=int.from_bytes(data[start:start+4],"big")
            require(start>=8192 and data[start+4]==2,"region format")
            raw=zlib.decompress(data[start+5:start+4+n])
            if hashes:
                require(hashlib.sha256(raw).hexdigest()==hashes[x,z],"wrong checkpoint")
            root=nbtlib.File.parse(io.BytesIO(raw))
            require((root["xPos"],root["zPos"])==(x,z),"coordinate")
            for s in root["sections"]:
                if "block_states" in s:
                    result[x,z,int(s["Y"])]=s
    require(len(result)==32*24,"missing sections")
    return result


def unpack(container,blocks):
    palette=container["palette"]
    size=4096 if blocks else 64
    if len(palette)==1:
        return [palette[0]]*size
    bits=max(4 if blocks else 1,(len(palette)-1).bit_length())
    step=64//bits
    mask=(1<<bits)-1
    array=container["data"]
    require(len(array)==(size+step-1)//step,"storage length")
    return [palette[(int(array[i//step])>>((i%step)*bits))&mask] for i in range(size)]


def compare(name,a,b):
    require(a.keys()==b.keys(),"section coordinates")
    changed=set()
    counts={}
    for pos in a:
        for key in ("block_states","biomes"):
            left,right=a[pos][key],b[pos][key]
            if left["palette"]==right["palette"] and list(left.get("data",()))==list(right.get("data",())):
                continue
            for x,y in zip(unpack(left,key=="block_states"),unpack(right,key=="block_states"),strict=True):
                if x!=y:
                    changed.add(pos[:2])
                    pair=(key,str(x.get("Name")) if key=="block_states" else str(x),
                          str(y.get("Name")) if key=="block_states" else str(y))
                    counts[pair]=counts.get(pair,0)+1
    print(name,"chunks",len(changed),"changed positions",sum(counts.values()))
    return [[name,*k,n] for k,n in sorted(counts.items())]


def main(output):
    samples={}
    with zipfile.ZipFile(EXP/"regions.zip") as z:
        for file in sorted(z.namelist()):
            name=Path(file).stem
            with (EXP/"runs/cycles"/name/"writes.csv").open() as stream:
                checks={(int(r["x"]),int(r["z"])):r["full"] for r in csv.DictReader(stream)}
            samples[name]=chunks(z.read(file),checks)
    with zipfile.ZipFile(EXP/"closed.zip") as z:
        samples["closed"]=chunks(z.read("world/region/r.6.6.mca"))
    result=[]
    for a,b in [("2-0","2-1"),("3-0","3-1"),("2-0","3-0"),("2-0","closed")]:
        result.extend(compare(a+" to "+b,samples[a],samples[b]))
    output.mkdir(parents=True,exist_ok=True)
    write(output,"changes.csv",["comparison","container","before","after","count"],result)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,default=EXP)
    main(p.parse_args().output)
