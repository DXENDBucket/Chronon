"""Independent transition rules and strict first-divergence replay for experiment 48."""
import argparse
from collections import defaultdict
import csv
from dataclasses import asdict, dataclass
import hashlib
import json
from pathlib import Path
import zipfile

import entity_nbt as nbt
import line48_runs as host
from line48_runs import check, lab

NAMES=("solo","queue","full")
RAW=(1,3,1)
BASE=(0,0,64)
KEYS=("tick","station","step","source","hopper","input","work","output","filler","power","enabled","held","slots")
ACTIONS=("read","on","off","cancel","take","refill")


def table(path):
    with path.open(encoding="utf8",newline="") as stream:
        return list(csv.DictReader(stream))


def trace(path):
    rows=table(path)
    check(rows and all(tuple(r)==KEYS and r["station"] in NAMES for r in rows),"columns")
    return [{k:v if k in ("station","step","slots") else int(v) for k,v in r.items()} for r in rows]


def commands():
    by=defaultdict(list)
    for r in table(host.ACTIONS):
        t=int(r["tick"])
        name,op=r["station"],r["action"]
        check(1<=t<=64 and name in NAMES and op in ACTIONS,"command")
        by[t].append((name,op))
    return by


@dataclass
class Line:
    source:int
    hopper:int=0
    input:int=0
    work:int=0
    output:int=0
    filler:int=0
    power:int=0
    enabled:int=1
    held:int=0


def model(plan):
    """Model only the specified fixture. Input arrives before any powered intervals."""
    rows=[]
    lines={name:Line(raw,output=out,filler=26*64 if out else 0)
           for name,raw,out in zip(NAMES,RAW,BASE)}
    for tick in range(1,65):
        def emit(name,step):
            state=asdict(lines[name])
            # One stack per usable container in this fixture. Full's 26 dirt stacks
            # are fixed by their type, count, slot range and the maximum stack size.
            slots="|".join(f"0={state[k]}" if state[k] else "-"
                           for k in ("source","hopper","input","output"))
            rows.append(dict(tick=tick,station=name,step=step,**state,slots=slots))
        for name in NAMES:
            emit(name,"begin")
        veto=refill=None
        for name,op in plan.get(tick,()):
            s=lines[name]
            if op in ("on","off"):
                check(s.power!=int(op=="on"),"power transition")
                s.power=int(op=="on")
            elif op=="cancel":
                veto=name
            elif op=="take":
                check(s.output>0,"withdrawal")
                s.output-=1
                s.held+=1
            elif op=="refill":
                refill=name
            else:
                check(op=="read","unknown input")
            emit(name,op)
        for name,s in lines.items():
            # The hopper pushes before pulling. Neither a full input nor a lock is scripted.
            if tick in (1,9,17,25):
                check(not s.power,"unexpected order ambiguity")
                s.input+=s.hopper
                s.hopper=int(s.source>0)
                s.source-=s.hopper
            if not s.power or not s.input:
                continue
            s.work=min(8,s.work+1)
            if s.work!=8 or s.output==64:
                continue
            emit(name,"attempt")
            if name==refill:
                check(s.output==63 and s.held==1,"listener supply")
                s.output+=1
                s.held-=1
                emit(name,"listener_filled")
            emit(name,"denied" if name==veto else "approved")
            if name!=veto and s.output<64:
                s.input-=1
                s.work=0
                s.output+=1
                emit(name,"finished")
        for name in NAMES:
            emit(name,"end")
    return rows


def balance(row):
    i=NAMES.index(row["station"])
    return sum(row[k] for k in ("source","hopper","input","output","held"))-BASE[i]-RAW[i]


def divergence(expected,actual):
    """No knowledge of which program produced actual. Report the first effect, including a missing row."""
    for i in range(max(len(expected),len(actual))):
        a=expected[i] if i<len(expected) else None
        b=actual[i] if i<len(actual) else None
        if a==b:
            continue
        where=min((r for r in (a,b) if r),key=lambda x:x["tick"])
        field=next((key for key in KEYS if a[key]!=b[key]),"") if a and b else "row"
        def get(row):
            return "missing" if not row else row["step"] if field=="row" else row[field]
        def event(row):
            return "missing" if not row else f'{row["tick"]} {row["station"]} {row["step"]}'
        return dict(row=i+1,tick=where["tick"],station=where["station"],step=(b or a)["step"],field=field,
                    expected=get(a),actual=get(b),expected_event=event(a),actual_event=event(b),
                    balance=balance(b) if b else "")
    return None


def exact(label,expected,actual):
    mismatch=divergence(expected,actual)
    check(not mismatch,f"{label}: {mismatch}")
    check(all(balance(s)==0 for s in actual),label+" conservation")


def integer(tag,key,kind=3):
    check(tag[key][0]==kind,"integer type")
    return int.from_bytes(tag[key][1],"big",signed=True)


def inventory(tag):
    typ,(element,items)=tag[b"Items"]
    check(typ==9 and (element==10 or (element==0 and not items)),"inventory NBT")
    out={}
    for item in items:
        slot=integer(item,b"Slot",1)
        check(slot not in out and set(item)=={b"Slot",b"id",b"count"} and item[b"id"][0]==8,"stack data")
        out[slot]=(item[b"id"][1].decode("ascii"),integer(item,b"count"))
    return out


def checkpoint(path):
    """Recover the authoritative 12 inventories and three progress values from Anvil region (0,0)."""
    with zipfile.ZipFile(path) as z:
        region=z.read("region/r.0.0.mca")
    root=nbt.compound(nbt.decode(nbt.region(region)[33]))
    check(integer(root,b"xPos")==integer(root,b"zPos")==1,"wrong chunk")
    typ,(element,entries)=root[b"block_entities"]
    check(typ==9 and element==10 and len(entries)==12,"block entity count")
    cells={tuple(integer(e,k) for k in (b"x",b"y",b"z")):e for e in entries}
    check(len(cells)==12,"duplicate coordinates")
    rows=[]
    for name,x,raw,out in zip(NAMES,(18,23,28),RAW,BASE):
        for y,block in enumerate(("minecraft:barrel","stone_line:press","minecraft:hopper","minecraft:barrel"),4):
            tag=cells[x,y,20]
            check(tag[b"id"]==(8,block.encode()),"wrong block entity")
            stacks=inventory(tag)
            wanted={}
            if y==5:
                wanted={0:("minecraft:cobblestone",raw)}
            if y==4 and out:
                wanted={i:("minecraft:dirt",64) for i in range(1,27)}
                wanted[0]=("minecraft:stone",64)
            check(stacks==wanted,"checkpoint inventory")
            work=integer(tag,b"Work") if y==5 else ""
            rows.append(dict(station=name,x=x,y=y,z=20,id=block,work=work,stacks=len(stacks),
                             cobble=raw if y==5 else 0,stone=out if y==4 else 0,dirt=1664 if y==4 and out else 0))
    return rows


def provenance(root):
    meta=json.loads((root/"manifest.json").read_text())
    check(meta["sources"]==host.sources() and meta["flags"]==lab.FLAGS and
          meta["properties"]==lab.PROPS and [tuple(r) for r in meta["plan"]]==list(host.PLAN),"driver")
    check(meta["variants"]=={k:hashlib.sha256(host.variant(k).encode()).hexdigest() for k in host.VARS},"variants")
    check(set(meta["jars"])==set(host.VARS)|{"probe"} and len(set(meta["jars"].values()))==len(host.VARS)+1,"builds")
    check(set(meta["files"])=={k+".csv" for k,*_ in host.PLAN}|{"checkpoint.zip"} and
          all(lab.digest(root/k)==v for k,v in meta["files"].items()),"raw data")
    check(meta["checkpoint"]==meta["files"]["checkpoint.zip"] and meta["input"]==
          {k:(lab.digest(host.SNAP) if t==1 else meta["checkpoint"]) for k,_,t,_ in host.PLAN},"initial state")

def select(rows,lo,hi):
    return [r for r in rows if lo<=r["tick"]<=hi]


def write(out,name,rows):
    with (out/(name+".csv")).open("w",encoding="utf8",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def report(exp,out):
    root=exp/"runs"
    provenance(root)
    plan=commands()
    expected=model(plan)
    raw={label:trace(root/(label+".csv")) for label,*_ in host.PLAN}
    for label,_,a,b in host.PLAN[:3]:
        exact(label,select(expected,a,b),raw[label])
    continuous=raw["continuous"]
    split=raw["seed"]+raw["resumed"]
    exact("restart",continuous,split)
    stored=checkpoint(root/"checkpoint.zip")
    for m in stored:
        if m["y"]!=5:
            continue
        saved=next(r for r in raw["seed"] if r["tick"]==36 and r["step"]=="end" and r["station"]==m["station"])
        loaded=next(r for r in raw["resumed"] if r["step"]=="begin" and r["station"]==m["station"])
        check(saved["work"]==m["work"]==loaded["work"] and saved["input"]==m["cobble"]==loaded["input"],
              "disk vs live state")
    check(plan[37]==[("solo","on")] and not plan[38],"minimal suffix")
    idle=model({t:ops for t,ops in plan.items() if t!=37 and t<=38})
    failures=[]
    targets={"wake":(37,"end","work",7,6,0),
             "double":(38,"finished","output",1,2,1),
             "early":(37,"attempt","step","end","attempt",0),
             "slot":(38,"finished","slots","-|-|-|0=1","-|-|-|26=1",0)}
    for name,(t,step,key,want,got,diff) in targets.items():
        baseline=select(expected,37,t)
        actual=raw[name]
        row=divergence(baseline,actual)
        check(row and row["station"]=="solo" and
              tuple(row[k] for k in ("tick","step","field","expected","actual","balance"))==(t,step,key,want,got,diff),
              f"unexpected first difference {name}: {row}")
        exact(name+" shorter",select(baseline,37,t-1),select(actual,37,t-1))
        if name=="slot":
            check([{k:r[k] for k in KEYS[:-1]} for r in actual]==
                  [{k:r[k] for k in KEYS[:-1]} for r in baseline],"old check must miss slot change")
        exact("without action "+name,select(idle,37,t),raw["idle-"+name])
        check(len(select(actual,t,t))>=6 and all(37<=r["tick"]<=t for r in actual),"mutant coverage")
        for station in NAMES[1:]:
            exact(name+" unrelated", [r for r in baseline if r["station"]==station],
                  [r for r in actual if r["station"]==station])
        failures.append(dict(variant=name,**row,command="37 solo on",ticks=t-36,without_action="pass"))
    totals=[]
    for name in NAMES:
        block=[r for r in split if r["station"]==name]
        end=block[-1]
        def at(step):
            return " ".join(str(r["tick"]) for r in block if r["step"]==step)
        i=NAMES.index(name)
        made=end["output"]+end["held"]-BASE[i]
        check(made==RAW[i] and made==sum(r["step"]=="finished" for r in block),"production")
        totals.append(dict(station=name,rows=len(block),supplied=RAW[i],made=made,attempt=at("attempt"),
                           denied=at("denied"),refilled=at("listener_filled"),finished=at("finished"),
                           held=end["held"],work=end["work"],balance=balance(end)))
    out.mkdir(exist_ok=True,parents=True)
    for key,rows in dict(expected=expected,checkpoint=stored,first=failures,summary=totals).items():
        write(out,key,rows)
    page=Path(__file__).with_name("line48_view.html").read_text(encoding="utf8")
    data=dict(reference=split,failures=failures,records={k:v for k,v in raw.items() if k in targets or k.startswith("idle-")})
    payload=json.dumps(data,separators=(",",":")).replace("<","\\u003c")
    (out/"replay.html").write_text(page.replace("__DATA__",payload),encoding="utf8",newline="\n")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("experiment",type=Path)
    action=p.add_mutually_exclusive_group(required=True)
    action.add_argument("--output",type=Path)
    action.add_argument("--check",type=Path,help="Compare a candidate against the complete script or an explicit interval")
    p.add_argument("--start",type=int,default=1)
    p.add_argument("--end",type=int,default=64)
    args=p.parse_args()
    if args.check:
        check(1<=args.start<=args.end<=64,"range")
        check(args.experiment.resolve()==host.EXP.resolve(),"use the canonical input script")
        wanted=select(model(commands()),args.start,args.end)
        actual=trace(args.check)
        difference=divergence(wanted,actual)
        print(json.dumps(difference or dict(ok=True,rows=len(actual)),ensure_ascii=False))
        return int(difference is not None)
    report(args.experiment,args.output)
    return 0


if __name__=="__main__":
    raise SystemExit(main())
