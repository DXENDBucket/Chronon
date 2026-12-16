"""Strict reader for the plain, inline entity records in the experiment 19 fixture."""
from io import BytesIO
import struct
import zlib

from deadline_report import require


def take(f,n):
    data=f.read(n)
    require(len(data)==n,"truncated record")
    return data


def number(f,width=4):
    return int.from_bytes(take(f,width),"big")


def compound(raw):
    # Retain numeric payloads and tag types bit for bit, including floating point.
    f=BytesIO(raw)

    def string():
        return take(f,number(f,2))

    def read(k,depth):
        require(1<=k<=12 and depth<=40,"invalid tag")
        if k==10:
            fields={}
            while (kind:=number(f,1)):
                key=string()
                require(key not in fields,"duplicate field")
                fields[key]=(kind,read(kind,depth+1))
            return fields
        if k==8:
            return string()
        if k==9:
            kind,n=number(f,1),number(f)
            require(n<=len(raw),"list size")
            return kind,[read(kind,depth+1) for _ in range(n)]
        if k in (7,11,12):
            n=number(f)
            require(n<=len(raw),"array size")
            return take(f,n*{7:1,11:4,12:8}[k])
        return take(f,(1,2,4,8,4,8)[k-1])

    require(take(f,3)==bytes([10,0,0]),"root")
    tag=read(10,0)
    require(not f.read(1),"trailing data")
    return tag


def decode(record):
    require(len(record)>=6 and len(record)==int.from_bytes(record[:4],"big")+4 and record[4]==2,"record length")
    d=zlib.decompressobj()
    raw=d.decompress(record[5:])
    require(d.eof and not d.unused_data,"deflate boundary")
    return raw


def location(header,i):
    n=struct.unpack_from(">I",header,i*4)[0]
    return (n>>8)*4096,n%256,struct.unpack_from(">I",header,i*4+4096)[0]


def region(data):
    slots={}
    for i in range(1024):
        p,sectors,stamp=location(data,i)
        if p==sectors==0:
            continue
        require(p>=8192 and p+4<=len(data) and sectors>0,"location")
        n=int.from_bytes(data[p:p+4],"big")+4
        require(n<=4096*sectors and p+n<=len(data),"region bounds")
        slots[i]=data[p:p+n]
    return slots


def contents(raw,i):
    root=compound(raw)
    x,z=i%32+192,i//32+192
    require(root[b"Position"]==(11,struct.pack(">ii",x,z)) and root[b"Entities"][0]==9,"position or list")
    kind,items=root[b"Entities"][1]
    require(kind==10 and items,"entities")
    members={}
    for item in items:
        require(item[b"UUID"][0]==11 and item[b"id"][0]==8,"identity")
        uuid=struct.unpack(">qq",item[b"UUID"][1])
        require(uuid not in members,"duplicate entity")
        members[uuid]=item
    return members
