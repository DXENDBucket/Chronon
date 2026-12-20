"""Trace first real client interaction to the saved position and the saved test inventories."""
import csv
import gzip
import struct
import place266_runs as d
from empty263_report import prev,s,check,cli
from terrain255 import unpack

nbt=d.d.nbt


def inventory(blob):
    player=nbt.compound(gzip.decompress(blob))
    check(player[b"playerGameType"]==(3,bytes(4)),"not survival")
    return sum(int.from_bytes(t[b"count"][1],"big") for t in player[b"Inventory"][1][1]
               if t[b"id"][1]==b"minecraft:stone_bricks")


def brick(raw):
    data=nbt.compound(nbt.decode(raw))
    layer,=[v for v in data[b"sections"][1][1] if v[b"Y"]==(1,b"\xfc")]
    states=layer[b"block_states"][1]
    palette=[v[b"Name"][1] for v in states[b"palette"][1][1]]
    check(2<=len(palette)<=16,"unexpected palette")
    packed=states[b"data"][1]
    def name(k):
        word=struct.unpack_from(">Q",packed,8*(k//16))[0]
        return palette[(word>>(4*(k%16)))&15]
    placed=[k for k in range(4096) if name(k)==b"minecraft:stone_bricks"]
    check(placed in ([],[4*256+3*16+11]),"extra or wrong location")
    return int(bool(placed))


def audit(tables,j,path,result):
    s.audit(tables,j,path,result)
    with (path/f"{j}-proof.csv").open() as f:proof=list(csv.DictReader(f))
    d.d.validate(j,proof)
    with (path/f"{j}-actions.csv").open() as f:actions=list(csv.DictReader(f))
    events=prev.parse(path/f"{j}-visit.csv.gz")
    check([v["a"] for v in events if v["event"]=="equipped"]==[7],"fixture")
    applied=[v for v in events if v["event"]=="placed"]
    check(len({a["x"] for a in actions})==len(actions) and
          len({v["x"] for v in applied})==len(applied),"duplicate action")
    left=sum(inventory((path/f"{j}-player{i}.bin").read_bytes()) for i in range(2))
    received=prev.read(path/f"{j}-receive.csv.gz")
    for action in actions:
        x=int(action["x"])
        check(x in range(32,225,32) and int(action["began"])<=int(action["call"])<=int(action["end"]),
              "bad client time")
        first=next(q for q in received if q["accepted"] and q["x"]==x)
        check(first["epoch"]<=int(action["began"]),"action before acceptance")
    total=0
    for i in range(1,8):
        x=i*32
        raw=(path/f"{j}-site{i}.bin").read_bytes()
        check(unpack(raw,x)["status"]=="minecraft:full","not saved")
        count=brick(raw)
        total+=count
        order=next(e for e in events if e["event"]=="order" and e["x"]==x)
        stop=next(e for e in events if e["event"]=="order" and e["ns"]>order["ns"])
        v=next(a for a in tables["visit"] if a["job"]==j and a["cycle"]==1 and a["x"]==x)
        call=next((a for a in actions if int(a["x"])==x),None)
        back=next((e for e in applied if e["x"]==x),None)
        if count:check(call and back and back["a"]==x*32+21 and back["c"] in (0,2),"server receipt")
        tables["action"].append(dict(job=j,x=x,apply=v["apply"],sim=v["sim"],send=v["send"],
            margin_ms=v["apply_margin"]/1e6 if v["apply"]>=0 else "",
            called=int(call["call"])-order["epoch"] if call else -1,client_x=call["px"] if call else "",
            prediction=call["result"] if call else -1,server=back["ns"]-order["ns"] if back else -1,
            returned=back["c"] if back else -1,remaining=back["b"] if back else -1,
            step=back["step"] if back else -1,before=int(bool(back and back["ns"]<stop["ns"])),saved=count))
    check(total+left==7,"lost or duplicated brick")
    tables["bricks"].append(dict(job=j,attempts=len(actions),server=len(applied),saved=total,left=left,
        skipped=sum(int(v["skip"]) for v in proof)))


def report(root,out):
    extra=[]
    for j in d.JOBS:
        extra.extend(f"{j}-{k}" for k in ("proof.csv","actions.csv","player0.bin","player1.bin"))
        extra.extend(f"{j}-unvisited{i}.{suffix}" for i in (8,9) for suffix in ("txt","bin"))
        extra.extend(f"{j}-site{i}.bin" for i in range(1,8))
    prev.report(root,out,d,lambda _:[],extra,audit)


if __name__=="__main__":cli(report)
