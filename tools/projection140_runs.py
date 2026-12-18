"""Record deterministic slot cuts. No server, sockets, disk durability or timing."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import platform
import re

from projection140 import Page,Replica,check

ROOT=Path(__file__).resolve().parents[1]
HOST=ROOT/"experiments/136/runs/Cwhole.txt"
ITEMS=(b"minecraft:cobblestone",b"minecraft:stone")
FLUIDS=(b"demo:water",b"demo:oil",b"demo:acid")
TANKS=64
WIDTHS=(1,8,9,32,64,119,120,121,128)


def sources():
    files=(ROOT/"tools/projection140.py",Path(__file__).resolve(),HOST)
    return {p.relative_to(ROOT).as_posix():sha256(p.read_bytes()).hexdigest() for p in files}


class Recording:
    def __init__(self,name,page):
        self.name,self.page=name,page
        self.rows=[]
        self.observe("start")

    def observe(self,event):
        p=self.page
        touched=len(p.old)
        old=p.cut
        delta=p.seal() if self.rows else b""
        check(p.cut==old+int(bool(self.rows)),"cut")
        self.rows.append(dict(case=self.name,event=event,cut=p.cut,writes=p.writes,boxes=p.boxes,
                              touched=touched,full=p.snapshot().hex(),indexed=p.snapshot(True).hex(),
                              delta=delta.hex()))


def host_rows():
    """Drive the inventory using the two 131 controllers. Check against 136, not our own log."""
    p=Page.load(ITEMS,[(1,1)]*8+[(0,0)]*8+[(2,64)])
    rec=Recording("host136",p)
    work=[0]*8
    latch=first=False

    def count(i):
        return p.get(i)[1]

    def view(code,i):
        # One detached object request. Remaining reads stay in the two columns.
        box=p.box(i)
        check(box["count"]==count(i),"read")
        box["count"]=65535
        cells=" ".join(f"{work[j]}/{count(j)}/{count(8+j)}" for j in range(8))
        rec.observe(f"EV {code}{i} "+cells)

    def transfer(i,j):
        p.move(i,j,1,64)
        if not count(i):
            work[i]=0

    for tick in range(1,17):
        canceled=made=0
        for i in range(8):
            if not count(i) or (tick==7 and i==1):
                continue
            work[i]=min(8,work[i]+1)
            if work[i]<8 or count(8+i)==64:
                continue
            if i in (0,2,4,7):
                view("B",i)
                if i==0:
                    first=not latch
                    if first:
                        transfer(1,7)
                        latch=True
                        canceled|=1<<i
                        view("X",i)
                        continue
                if first and i==2:
                    transfer(7,1)
                    transfer(2,7)
                view("R",i)
            if not count(i) or count(8+i)==64:
                continue
            p.move(i,8+i,1,64,product=2)
            made|=1<<i
            work[i]=0
            if i in (3,5,7):
                view("F",i)
                if first and i==3:
                    transfer(7,2)
                    p.move(16,12,64,64)
                if first and i==5:
                    p.move(12,16,64,64)
                if i==7:
                    first=False
                view("A",i)
        packed=sum(v<<(4*i) for i,v in enumerate(work))
        rec.observe(f"tick={tick} work={packed} canceled={canceled} made={made}")
    expected=[]
    for line in HOST.read_text(encoding="ascii").splitlines():
        if line.startswith("EV "):
            expected.append(line)
        if line.startswith("LINE tick="):
            expected.append(re.sub(r" time=\d+","",line[5:].split(" reads=")[0]))
    check(len(expected)==34 and [r["event"] for r in rec.rows[1:]]==expected,"136 order or observation")
    return rec.rows


def tank(i):
    return (8000,16000,32000,64000)[i%4]


def initial_fluid(i):
    return (1+i//8%3,1+(i*17437+33000)%tank(i)) if i%5 else (0,0)


def edges(tick):
    for start in range(TANKS):
        for length in (1,5):
            yield start,(start+length)%TANKS,1+(start*3571+tick*769+length*619)%4096


def fluid_rows():
    p=Page.load(FLUIDS,[initial_fluid(i) for i in range(TANKS)])
    rec=Recording("fluid",p)
    for tick in range(1,33):
        history=[]
        moved=canceled=0
        for src,dst,limit in edges(tick):
            a,x=p.get(src)
            b,y=p.get(dst)
            amount=min(limit,x,tank(dst)-y) if b in (0,a) else 0
            cancel=bool(amount and (x+y+tick)%11==0)
            history.append((src,dst,a,x,b,y,amount,cancel))
            if cancel:
                canceled+=1
            elif amount:
                p.move(src,dst,amount,tank(dst))
                moved+=amount
        digest=sha256(repr(history).encode("ascii")).hexdigest()
        rec.observe(f"{tick} {moved} {canceled} {digest}")
    return rec.rows


def names(d):
    return tuple(f"demo:stack/{i:05d}".encode("ascii") for i in range(d))


def pairs(style,k):
    slots=[]
    for i in range(128):
        empty=style=="relocate" or (style=="mixed" and i%8==0)
        slots.extend(((1,1),(0,0)) if empty else ((1,32),(1,32)))
    p=Page.load(names(1),slots)
    rec=Recording(f"{style}-{k}",p)
    for i in range(k):
        p.move(2*i,2*i+1,1,64)
    rec.observe("commit")
    return rec.rows


def cases():
    yield from host_rows()
    yield from fluid_rows()
    for style in ("count","relocate","mixed"):
        for k in WIDTHS:
            yield from pairs(style,k)
    for occupied,d in ((0,1),(1,1),(32,1),(47,1),(48,1),(128,1),(256,1),
                       (128,64),(128,128),(128,256),(256,256)):
        slots=[(i%d+1,32) if i<occupied else (0,0) for i in range(256)]
        yield from Recording(f"occupancy-{occupied}-{d}",Page.load(names(d),slots)).rows


def failure_probes():
    rows=[]
    p=Page.load(ITEMS,[(1,1),(0,0)])
    base=p.snapshot()
    peer=Replica(1)
    peer.accept(base)
    p.move(0,1,1,64)
    one=p.seal()
    frozen=p.snapshot()
    p.move(1,0,1,64)
    two=p.seal()
    check(p.get(0)==peer.slots[0],"ABA")

    def reject(name,reader,packet,reason):
        before=reader.cut,reader.names,reader.slots
        try:
            reader.accept(packet)
        except ValueError as e:
            check(str(e)==reason and before==(reader.cut,reader.names,reader.slots),name)
            rows.append(dict(probe=name,expected=reason,observed=str(e)))
        else:
            raise ValueError(name+" accepted")

    reject("out_of_order",peer,two,"gap")
    reject("damaged_body",peer,one[:-5]+bytes((one[-5]^1,))+one[-4:],"crc")
    peer.accept(one)
    reject("duplicate",peer,one,"stale")
    peer.accept(two)
    reject("delayed_save",peer,frozen,"stale")
    disk=Replica(1)
    disk.accept(frozen)
    check(disk.slots[0]==(0,0) and p.get(0)==(1,1),"frozen snapshot")
    rows.append(dict(probe="snapshot_after_live_reversal",expected=0,observed=disk.slots[0][1]))
    # Roll back to cut zero. A subscriber that reused epoch 1 accepts the old future as valid.
    wrong=Replica(1)
    wrong.accept(base)
    resumed=wrong.restore(2)
    wrong.accept(one)
    peer=Replica(2)
    peer.accept(resumed.snapshot())
    reject("rollback_old_branch",peer,one,"stale")
    resumed.move(0,1,1,64,product=2)
    forward=resumed.seal()
    peer.accept(forward)
    check(wrong.slots[1]==(1,1) and peer.slots[1]==(2,1),"same-cut wrong material")
    rows.append(dict(probe="unsafe_epoch_reuse_old_kind",expected=1,observed=wrong.slots[1][0]))
    rows.append(dict(probe="fresh_epoch_new_kind",expected=2,observed=peer.slots[1][0]))
    rebound=Replica(2,1)
    reject("reconnect_without_base",rebound,forward,"gap")
    rebound.accept(resumed.snapshot())
    check(rebound.slots==peer.slots,"reconnect")
    reject("stale_reconnect",Replica(1,2),frozen,"stale")
    box=resumed.box(1)
    box["count"]=0
    check(resumed.get(1)==(2,1),"alias")
    rows.append(dict(probe="detached_copy",expected=1,observed=resumed.get(1)[1]))
    resumed.move(1,0,1,64)
    middle=resumed.get(1)[1]
    resumed.move(0,1,1,64)
    noop=resumed.seal()
    peer.accept(noop)
    check(middle==0 and peer.slots==rebound.slots and peer.cut==rebound.cut+1,"ABA observed")
    rows.append(dict(probe="aba_prefix",expected=0,observed=middle))
    rows.append(dict(probe="aba_final",expected=1,observed=peer.slots[1][1]))
    return rows


def record(path):
    path.mkdir(parents=True,exist_ok=False)
    data=b"".join((json.dumps(row,sort_keys=True)+"\n").encode("ascii") for row in cases())
    (path/"frames.jsonl").write_bytes(data)
    info=dict(python=platform.python_version(),sources=sources(),frames=sha256(data).hexdigest(),
              probes=failure_probes())
    (path/"manifest.json").write_text(json.dumps(info,indent=2)+"\n",encoding="ascii",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs",type=Path)
    record(parser.parse_args().runs)
