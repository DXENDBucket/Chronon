"""Check the exact wire images, preserving list order except for a diagnostic coordinate join."""
from collections import defaultdict
import hashlib
import json
import re
import struct
from unittest.mock import patch

import record176_runs as d
import checkpoint174_report as base
import entity_nbt as nbt
from checkpoint174_report import check,write,cli

META=struct.Struct(">I5q")
COUNT=4*64*76
LIST=b"\x09\x00\x0eblock_entities\x0a"+struct.pack(">I",COUNT)
END=re.compile(b"\x08\x00\x02id\x00\x10(?:minecraft:hopper|minecraft:barrel|stone_line:press)\x00")
XYZ=re.compile(b"\x03\x00\x01([xyz])(.{4})",re.S)


def polynomial(x):
    for _ in range(8):
        x=(x>>1)^(0x82f63b78 if x&1 else 0)
    return x


TABLE=[polynomial(i) for i in range(256)]


def crc32c(data):
    x=0xffffffff
    for v in data:
        x=TABLE[(x^v)&255]^(x>>8)
    return x^0xffffffff


def frames(path):
    with path.open("rb") as f:
        while header:=f.read(META.size):
            idx,raw,compress,finish,tag,inside=META.unpack(header)
            length=f.read(4)
            n=int.from_bytes(length,"big")
            check(5<n<16*1024*1024,"length")
            frame=length+f.read(n)
            decoded=nbt.decode(frame)
            check(len(decoded)==raw and 0<=inside<=tag and inside<=compress and finish>=0,"deflate")
            yield dict(id=idx,plain=raw,deflate=compress+finish,tag_only=tag-inside,
                       tag=tag,finish=finish,zip_inside=inside),frame,decoded


def split(raw):
    # This fixture has four native record shapes at a given cut. Learn the shapes from
    # the first occurrences. The exact bytes of all other fields must remain invariant.
    start=raw.index(LIST)+len(LIST)
    check(raw.count(LIST)==1,"block entity list")
    bodies=[]
    cursor=start
    for m in END.finditer(raw,start):
        bodies.append(raw[cursor:m.end()])
        cursor=m.end()
        if len(bodies)==COUNT: break
    check(len(bodies)==COUNT,"entry boundaries")
    return raw[:start],bodies,raw[cursor:]


def compare(left,right,x,z):
    before,a,after=split(left)
    other,b,rest=split(right)
    check(before==other and after==rest,"different field outside block_entities")
    # Compare the exact multiset. Then independently verify unique coordinates and typed bodies.
    check(sorted(a)==sorted(b),"payload mismatch")
    occupied=set()
    shapes=set()
    for record in a:
        xyz=XYZ.findall(record)
        check(len(xyz)==3,"missing coordinates")
        fields=dict(xyz)
        pos=tuple(int.from_bytes(fields[key],"big",signed=True) for key in (b"x",b"y",b"z"))
        check(pos not in occupied and pos[0]//16==x and pos[2]//16==z and pos[0]%2==pos[2]%2==0 and
              -59<=pos[1]<=319 and (pos[1]+59)%5<4,"block position")
        occupied.add(pos)
        shape=XYZ.sub(lambda m:m.group(1),record)
        if shape not in shapes:
            nbt.compound(b"\x0a\0\0"+record)
            shapes.add(shape)
    check(len(shapes)==4,"expected four templates")
    diff=[i for i,(p,q) in enumerate(zip(a,b)) if p!=q]
    def position(row):
        t=nbt.compound(b"\x0a\0\0"+row)
        return " ".join(str(int.from_bytes(t[k][1],"big",signed=True)) for k in (b"x",b"y",b"z"))
    k=diff[0] if diff else -1
    return dict(entries=len(a),out_of_order=len(diff),first=k,first_p=position(a[k]),first_c=position(b[k]))


def audit(data,folder,n):
    names=list(d.Trial(n).JOBS)
    meta=json.loads((folder/"runs/manifest.json").read_text())
    check(d.lab.manifest(folder/"frames")==meta["frames"] and
          set(meta["frames"])=={j+".bin" for j in names},"frame hashes")
    streams={}
    for j in names:
        req=base.read(folder/f"requests/{j}.csv.gz")
        fixed=[t for t in req if t["kind"]>=2]
        check(len(fixed)==2*n,"record count")
        streams[j[-1]]=zip(fixed,frames(folder/f"frames/{j}.bin"),strict=True)
    for p,c in zip(streams["P"],streams["C"],strict=True):
        for j,(req,(stats,frame,raw)) in zip(("P","C"),(p,c)):
            check(req["id"]==stats["id"] and req["bytes"]==len(frame) and req["crc"]==crc32c(frame),"link")
            prep=req["file"]-req["enter"]
            other=prep-stats["deflate"]-stats["tag_only"]
            check(other>=0,"overcount")
            data["records"].append(dict(n=n,arm=j,step=req["step"],**stats,compressed=len(frame),
                prep=prep,other=other,sha256=hashlib.sha256(raw).hexdigest()))
        req=p[0]
        data["comparison"].append(dict(n=n,step=req["step"],x=req["x"],z=req["z"],
            identical=int(p[1][1]==c[1][1]),same_raw=int(p[1][2]==c[1][2]),
            **compare(p[1][2],c[1][2],req["x"],req["z"])))
    for arm in "PC":
        for kind in ("pre","tail"):
            rows=[r for r in data["records"] if r["n"]==n and r["arm"]==arm and (r["step"]==1023)==(kind=="pre")]
            check(len(rows)==n,"stage")
            data["costs"].append(dict(n=n,arm=arm,part=kind,plain=sum(t["plain"] for t in rows),
                compressed=sum(t["compressed"] for t in rows),**{k+"_ms":sum(t[k] for t in rows)/1e6 for k in
                ("prep","deflate","tag_only","other","finish")}))


def report(root,out):
    data=defaultdict(list)
    for n in d.COUNTS:
        audit(data,root/str(n),n)
    with patch.object(base.d,"Trial",d.Trial):
        base.report(root,out)
    import record176_replay as bench
    run=json.loads((root/"replay.json").read_text(encoding="utf8"))
    check(run["input"]==d.lab.digest(root/bench.FRAME) and run["source"]==d.lab.digest(bench.Path(bench.__file__)),
          "replay input")
    check([(r["pair"],r["arm"]) for r in run["results"]]==[(i,k) for i,order in
          enumerate((bench.ARMS,*bench.ORDERS),-1) for k in order],"replay order")
    for level in (1,6):
        rows=[t for t in run["results"] if int(t["arm"][0])==level]
        check(len({(t["digest"],t["size"],t["sectors"]) for t in rows})==1 and
              all(t["ns"]>0 and t["cpu"]>=0 for t in rows),"nonrepeatable zlib")
        for row in rows:
            data["replay"].append(dict(pair=row["pair"],level=level,workers=row["arm"][1],
                bytes=row["size"],sectors=row["sectors"],wall_ms=row["ns"]/1e6,cpu_ms=row["cpu"]/1e6))
    write(data,out)


if __name__=="__main__":
    cli(report)
