"""Encode the host capture relative to snapshot 19, then verify the complete replay in memory."""
import argparse
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path
import struct
import zipfile
import zlib

import sync_runs as sync

ROOT=sync.lab.ROOT
EXP=ROOT/"experiments/33"
WRITES=ROOT/"experiments/26/runs/0/writes0.csv"
PATCH=EXP/"region.gz"
META=EXP/"capture.json"
ALL=[(192+i%32,200+i//32) for i in range(512)]
HEADER=8192


def require(test,error):
    if not test:
        raise ValueError(error)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def original():
    with zipfile.ZipFile(sync.FIXTURE) as z:
        return z.read("world/region/r.6.6.mca")


def trace():
    with WRITES.open(newline="") as src:
        rows=list(csv.DictReader(src))
    coords=[(int(r["x"]),int(r["z"])) for r in rows]
    require(len(rows)==len(set(coords))==480 and set(coords)<=set(ALL),"coverage")
    require(all(int(r["row"])==i//40 and int(r["phase"])==0 for i,r in enumerate(rows)),"groups")
    require(all(int(a["file_stop"])<=int(b["file_start"]) for a,b in zip(rows,rows[1:])),"order")
    return rows,coords


def slot(x,z):
    return ((x&31)+32*(z&31))*4


def layout(buf,p):
    start=int.from_bytes(buf[p:p+3],"big")
    count=buf[p+3]
    require(start>=2 and 0<count<256,"invalid sector range")
    return start*4096,set(range(start,start+count))


def chunk(buf,p):
    pos,sectors=layout(buf,p)
    n=int.from_bytes(buf[pos:pos+4],"big")
    data=buf[pos:pos+n+4]
    require(len(data)==n+4 and data[4]==2 and (n+4099)//4096==len(sectors),"chunk framing")
    return data


def xor(a,b):
    return (int.from_bytes(a,"little")^int.from_bytes(b,"little")).to_bytes(max(len(a),len(b)),"little")


def encode(folder,out):
    meta=json.loads((folder/"capture.json").read_text())
    raw=io.BytesIO()
    base=original()
    for name,coords in [("before.mca",ALL),("after.mca",trace()[1])]:
        data=(folder/name).read_bytes()
        require(sha(data)==meta["files"][name],"source capture")
        raw.write(struct.pack(">I",len(data)))
        raw.write(data[:HEADER])
        for pos in coords:
            p=slot(*pos)
            a=zlib.decompress(chunk(base,p)[5:])
            b=zlib.decompress(chunk(data,p)[5:])
            raw.write(struct.pack(">I",len(b)))
            raw.write(xor(a,b))
        base=data
    out.mkdir(exist_ok=False,parents=True)
    (out/PATCH.name).write_bytes(gzip.compress(raw.getvalue(),mtime=0))
    meta.update(zlib=zlib.ZLIB_RUNTIME_VERSION,patch=sync.lab.digest(out/PATCH.name),
                reference=sync.lab.digest(WRITES),decoder=sync.lab.digest(Path(__file__)))
    (out/META.name).write_text(json.dumps(meta,indent=2)+"\n",encoding="utf8",newline="\n")
    prepare(out)


def decode(stream,base,coords,digest):
    n=struct.unpack(">I",stream.read(4))[0]
    data=bytearray(base.ljust(n,b"\0"))
    data[:HEADER]=stream.read(HEADER)
    for xy in coords:
        p=slot(*xy)
        a=zlib.decompress(chunk(base,p)[5:])
        length=struct.unpack(">I",stream.read(4))[0]
        delta=stream.read(max(length,len(a)))
        b=xor(a,delta)[:length]
        packed=zlib.compress(b)
        at,_=layout(data,p)
        data[at:at+len(packed)+5]=struct.pack(">IB",len(packed)+1,2)+packed
    require(sha(data)==digest,"reconstruction mismatch, check zlib version")
    return bytes(data)


def build(before,after,rows,coords):
    # Validate each intermediate header, including sectors subsequently reused.
    occupied={0,1}
    for p in range(0,4096,4):
        if before[p:p+4]==bytes(4):
            continue
        _,old=layout(before,p)
        require(not occupied & old,"overlapping input")
        occupied.update(old)
    result=bytearray(before.ljust(len(after),b"\0"))
    plan=io.BytesIO()
    for row,xy in zip(rows,coords,strict=True):
        p=slot(*xy)
        at,new=layout(after,p)
        _,old=layout(before,p)
        require(not new & occupied,"live sector overwritten")
        data=chunk(after,p)
        require(len(data)==int(row["zlib"])+5 and sha(zlib.decompress(data[5:]))==row["full"],"host payload")
        occupied.update(new)
        occupied.difference_update(old)
        result[at:at+len(data)]=data
        result[p:p+4]=after[p:p+4]
        result[p+4096:p+4100]=after[p+4096:p+4100]
        plan.write(struct.pack(">III",p,at,len(data))+data)
    require(result==after,"replay disagrees with checkpoint")
    return plan.getvalue()


def prepare(folder=EXP,tmp=None):
    meta=json.loads((folder/META.name).read_text())
    path=folder/PATCH.name
    require(meta["patch"]==sync.lab.digest(path) and meta["reference"]==sync.lab.digest(WRITES)
            and meta["decoder"]==sync.lab.digest(Path(__file__)) and meta["matched"]==480 and meta["checked"]
            and meta["capture"]==sync.lab.digest(Path(__file__).with_name("region_capture.py")),"provenance")
    require(meta["sources"]["experiments/19/snapshot.zip"]==sync.lab.digest(sync.FIXTURE),"snapshot")
    rows,coords=trace()
    with gzip.open(path,"rb") as stream:
        before=decode(stream,original(),ALL,meta["files"]["before.mca"])
        after=decode(stream,before,coords,meta["files"]["after.mca"])
        require(not stream.read(1),"trailing data")
    plan=build(before,after,rows,coords)
    if tmp is not None:
        for name,data in (("before",before),("after",after),("plan",plan)):
            (tmp/name).write_bytes(data)
    return dict(before=sha(before),after=sha(after),plan=sha(plan),
                payload=len(plan)-12*len(rows),headers=HEADER*len(rows))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    encode(args.capture,args.output)
