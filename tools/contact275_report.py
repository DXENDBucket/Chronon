"""Link original collision reads, exact ordered positions and first-use effects across two JVMs."""
import csv
import gzip
import struct
from collections import Counter,defaultdict
import contact275_runs as d
import service272_report as old
from service272_report import check,prior,prev,cli,xcoord
from place266_report import nbt

GRAVITY=-.08*struct.unpack(">f",struct.pack(">f",.98))[0]


def client(path):
    with gzip.open(path,"rt",encoding="ascii") as stream:
        return [dict(v,**{k:int(v[k]) for k in ("ns","epoch","x","id","tick")},
                     y=float(v["y"]),value=float(v["value"])) for v in csv.DictReader(stream)]


def support(blob):
    data=nbt.compound(nbt.decode(blob))
    sec,=[v for v in data[b"sections"][1][1] if v[b"Y"]==(1,b"\xfc")]
    states=sec[b"block_states"][1]
    blocks=states[b"palette"][1][1]
    check(2<=len(blocks)<=16,"palette")
    index=3*256+3*16+10
    encoded=struct.unpack_from(">Q",states[b"data"][1],8*(index//16))[0]
    return blocks[(encoded>>(4*(index%16)))&15][b"Name"][1].decode("ascii")


def items(rows,event):
    return [v for v in rows if v["event"]==event]


def input_pairs(c,s):
    tx=items(c,"motion")
    rx=items(s,"motion")
    check(tx and [(v["value"],v["y"]) for v in tx]==
          [(xcoord(v["a"]),xcoord(v["b"])) for v in rx],"movement gap")
    return list(zip(tx,rx))


def timeline(tables,j,path,extra=None):
    trace=client(path/(j+"-contact.csv.gz"))
    events=prev.parse(path/(j+"-visit.csv.gz"))
    first=next(v for v in events if v["event"]=="order")
    cut=next(v for v in events if v["event"]=="position" and v["x"]==0 and v["ns"]>first["ns"])
    server=[v for v in events if first["ns"]<=v["ns"]<cut["ns"]]
    check(trace[-1]["event"]=="end" and trace[-1]["value"]==5 and
          all(b["ns"]>=a["ns"] for a,b in zip(trace,trace[1:])),"client instrumentation")
    positions=items(trace,"position")
    check([(v["id"],v["x"]) for v in positions]==[(v["a"],v["x"]) for v in items(server,"position")],
          "position mismatch")
    check([p["id"] for p in positions]==[a["id"] for a in items(trace,"accept")] and
          all(a["value"]==a["id"] for a in items(trace,"accept")),"ack issue")
    check(len(items(trace,"use"))==len(items(trace,"predict"))==7,"use count")
    for x in range(32,225,32):
        c=[v for v in trace if v["x"]==x]
        s=[v for v in server if v["x"]==x]
        action,=[v for v in tables["packet"] if v["job"]==j and v["x"]==x]
        check(support((path/f"{j}-site{x//32}.bin").read_bytes())=="minecraft:grass_block","floor")
        chunk,=[v for v in c if v["event"]=="chunk" and v["value"]==x]
        predict,=items(c,"predict")
        use,=items(c,"use")
        check(chunk["ns"]<=predict["ns"]<=use["ns"] and use["value"]==action["sequence"],"use correlation")
        moves=input_pairs(c,s)
        gates=items(c,"gate")
        check(gates and all(v["value"]==1 for v in gates),"closed movement gate")
        packets={tx["ns"]:rx for tx,rx in moves}
        found=Counter()
        seq=[]
        for i,ev in enumerate(c):
            if ev["event"]!="enter":continue
            leave=next(k for k in range(i+1,len(c)) if c[k]["event"]=="leave")
            check(all(v["tick"]==ev["tick"] and v["id"]==ev["id"] for v in c[i:leave+1]),"move span")
            inputs=c[i+1:leave]
            lookups=items(inputs,"collision")
            mats=items(inputs,"material")
            known={int(v["value"]) for v in lookups}
            added=items(inputs,"layer")
            check(not added or extra and known=={0} and len(added)==len(lookups),"unauthorized layer")
            check(len(known)<=1 and len(mats)==sum(int(v["value"]) for v in lookups)+len(added),
                  "inconsistent contact")
            origin={0:"missing",1:"real",None:"none"}[next(iter(known),None)]
            start=ev["y"]
            after=c[leave]["y"]
            to=ev["value"]
            tag="other"
            if start==-60 and to==GRAVITY:
                gravity=next(a for a in reversed(c[:i]) if a["event"] in ("physics","position"))
                check(gravity["event"]=="physics" and gravity["value"]==to and
                      gravity["tick"]+1==ev["tick"],"velocity source")
                tag="fall" if after<start else "stand"
            if extra:origin=extra(ev,inputs,origin,tag)
            found[origin]+=1
            found[tag]+=1
            motion=next((v for v in c[leave+1:] if v["event"]=="motion" and v["tick"]==ev["tick"] and
                         v["id"]==ev["id"]),None)
            if tag=="fall":
                check(motion and motion["y"]==after and after==start+to,"unaccounted fall")
            seq.append(dict(job=j,x=x,id=ev["id"],tick=ev["tick"],source=origin,tag=tag,
                     before=int(ev["ns"]<chunk["ns"]),y=start,dy=to,after=after,
                     reads=len(lookups),state=mats[0]["value"] if mats else -1,
                     send=motion["ns"] if motion else -1,handled=packets[motion["ns"]]["ns"] if motion else -1))
        tables["moves"].extend(seq)
        corrections=items(s,"vertical")
        for event in corrections:
            pos=next(v for v in s[s.index(event)+1:] if v["event"] in
                     ("position","fast","motion","vertical","packet","ack"))
            check(pos["event"]=="position" and pos["step"]==event["step"],"new position")
            last=next(v for v in reversed(s[:s.index(event)]) if v["event"]=="motion")
            step,=[v for v in seq if v["handled"]==last["ns"]]
            check(step["tag"]=="fall" and xcoord(last["b"])==xcoord(event["a"]) and
                  last["c"]+1==pos["a"] and event["c"]==0,"collision ancestry")
            ack=next((a for a in items(s,"ack") if a["b"]==pos["a"]),None)
            tx,=[a for a in items(c,"accept") if a["id"]==pos["a"]]
            tables["correction"].append(dict(job=j,x=x,source=step["source"],tick=step["tick"],
                from_id=step["id"],server_id=last["c"],id=pos["a"],dy=step["dy"],
                before=step["before"],accepted_before_use=int(tx["ns"]<use["ns"]),
                issued=pos["ns"],ack=ack["ns"] if ack else -1,gate=int(pos["a"]==action["teleport"]),
                status=action["status"]))
        first=c[0]["ns"]
        tables["station"].append(dict(job=j,x=x,positions=len(items(c,"position")),gates=len(gates),
             messages=len(moves),real=found["real"],missing=found["missing"],layer=found["layer"],
             fall=found["fall"],stand=found["stand"],rejected=len(corrections),
             chunk=chunk["ns"]-first,predict=predict["ns"]-first,use=use["ns"]-first,
             last_id=use["id"],actual_id=action["teleport"],status=action["status"],saved=action["saved"]))

def report(root,out):
    def audit(tables,j,path,result):
        old.audit(tables,j,path,result)
        timeline(tables,j,path)
    jobs=d.JOBS
    extra=[*prior.extras(jobs),*(j+"-"+k+".csv.gz" for j in jobs for k in ("inline","contact"))]
    prev.report(root,out,d,lambda _:[],extra,audit)
    tables=defaultdict(list)
    prior.contrasts(tables,275,{j:root/"runs" for j in jobs},[tuple(jobs)])
    prev.write(tables,out)
    old.vertical(root,out,jobs)


if __name__=="__main__":cli(report)
