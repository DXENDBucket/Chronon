"""A two-word inventory checkpoint with a typed vanilla remainder. Single controlled publisher only."""
import gzip
import hashlib
import os
from pathlib import Path
import struct
import sys
from uuid import uuid4
import zlib

from cuts123_report import named
from line48_report import integer,inventory,nbt
from line48_runs import check


def digest(raw):
    return hashlib.sha256(raw).digest()


def phase(storage):
    data=nbt.compound(gzip.decompress(storage))
    return integer(data[b"data"][1][b"contents"][1][b"shared"][1],b"phase",4)


def barrels(root):
    check(integer(root,b"xPos")==integer(root,b"zPos")==0,"chunk")
    _,(_,blocks)=root[b"block_entities"]
    by_pos={tuple(integer(e,k) for k in (b"x",b"y",b"z")):e for e in blocks}
    check(len(by_pos)==len(blocks)==9 and (9,4,4) in by_pos,"layout")
    for group,z in enumerate((4,10)):
        for i,x in enumerate((2,5,8,11)):
            e=by_pos[x,4,z]
            check(e[b"id"]==(8,b"minecraft:barrel"),"barrel")
            yield group,i,e


def contents(word,i):
    n=word>>(8*i)&255
    check(n<=64,"overflow")
    name=b"minecraft:cobblestone" if i<2 else b"minecraft:stone"
    return (9,(10,[{b"count":(3,n.to_bytes(4,"big")),b"Slot":(1,b"\0"),b"id":(8,name)}])) if n else (9,(0,[]))


def freeze(record,storage,step,words,base):
    check(phase(storage)==step and len(words)==2,"cut")
    body=nbt.compound(nbt.decode(record))
    for g,i,e in barrels(body):
        # Require the full typed value including order, slot, item and absence of components.
        check(e.pop(b"Items")==contents(words[g],i),"word mismatch")
    remainder=zlib.compress(named(b"",10,body))
    header=struct.pack(">4sIIIII",b"CH62",step,*words,len(storage),len(remainder))
    check(len(base)==32,"anchor")
    payload=header+base+storage+remainder
    return payload+digest(payload)


def restore(packet,base=None):
    check(len(packet)>56 and digest(packet[:-32])==packet[-32:],"checksum")
    magic,step,a,b,n,m=struct.unpack_from(">4sIIIII",packet)
    check(magic==b"CH62" and len(packet)==56+n+m+32,"format")
    if base is not None: check(packet[24:56]==base,"mixed world")
    storage=packet[56:56+n]
    check(phase(storage)==step,"phase")
    body=nbt.compound(zlib.decompress(packet[56+n:-32]))
    words=(a,b)
    for g,i,e in barrels(body):
        check(b"Items" not in e,"duplicate authority")
        e[b"Items"]=contents(words[g],i)
        inventory(e)
    data=b"\x02"+zlib.compress(named(b"",10,body))
    return step,len(data).to_bytes(4,"big")+data,storage,words


def replace_zero(region,record):
    prev=nbt.region(region)
    p,sectors,_=nbt.location(region,0)
    check(0 in prev and len(record)<=4096*sectors,"unrepresentable record")
    out=region[:p]+record.ljust(4096*sectors,b"\0")+region[p+4096*sectors:]
    check(nbt.region(out)==prev|{0:record},"other slot changed")
    return out


def sync(path,raw):
    with path.open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())


def current(folder):
    token=(folder/"current").read_bytes()
    check(len(token)==36,"torn pointer")
    version=int.from_bytes(token[:4],"big")
    raw=(folder/f"cut-{version}").read_bytes()
    check(digest(raw)==token[4:] and restore(raw)[0]==version,"wrong generation")
    return raw


def publish(folder,raw,expected,fault=""):
    # One writer. An older asynchronous completion cannot replace a selected newer version.
    version=restore(raw)[0]
    found=restore(current(folder))[0] if (folder/"current").exists() else 0
    check(expected==found and version>found,"stale")
    target=folder/f"cut-{version}"
    # Unselected remnants of interrupted writes can be replaced on a retry.
    suffix=uuid4().hex
    tmp=folder/f"cut-{version}-{suffix}.tmp"
    if fault=="body":
        sync(tmp,raw[:len(raw)//2])
        os._exit(71)
    sync(tmp,raw)
    os.replace(tmp,target)
    if fault=="staged": os._exit(72)
    token=version.to_bytes(4,"big")+digest(raw)
    pending=folder/f"pending-{suffix}"
    sync(pending,token)
    if fault=="pointer": os._exit(73)
    os.replace(pending,folder/"current")
    if fault=="selected": os._exit(74)


if __name__=="__main__":
    folder,packet,fault=sys.argv[1:]
    check(fault in ("body","staged","pointer","selected"),"fault")
    publish(Path(folder),Path(packet).read_bytes(),7,fault)
