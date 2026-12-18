"""Charge actual serialization calls and decode the set of legal states on either side of a turn."""
from collections import defaultdict
import json
from unittest.mock import patch

import blast158_runs as d
from scale147_report import history,prior,wide,check,write,cli,prev,busiest
from delivery_chart import overlap
from capacity156_report import window


def counts(step,supply,end):
    stock=supply-min(end//8,1+step//8)
    made=max(0,step//8-1)
    units=[(0,n) for n in (stock,int(0<=step<end),int(8<=step<end+8)) if n]
    units.extend((1,min(64,made-i)) for i in range(0,made,64))
    return len(units),len(set(units)),(made+63)//64


def inventory(r,chunks,stacks):
    k=r["step"]
    m=r["cuts"]
    raw=64*min(stacks,1+k//512)
    a,b=[counts(t,raw,512*stacks) for t in (k-1,k)]
    copies=1 if r["wire"] else r["size"]//chunks
    expected={tuple((u*i+v*(m-i))*(1 if t==1 else copies)
                    for t,(u,v) in enumerate(zip(a,b))) for i in range(m+1)}
    hits=r["learned"]+r["repeated"]
    check((hits,r["learned"],r["items"]) in expected and r["exports"]==m*copies,"physical "+str(k))
    scale=(r["size"]//chunks)*r["wire"]
    check((r["logical"],r["output"],r["records"])==(hits*scale,r["items"]*scale,4*m*scale),
          "wire counts "+str(k))


def audit(rows,c,j,chunks,route=None):
    n,stacks,_=c
    end=stacks*512
    meter=int(not j.endswith("U"))
    decoded=0
    for r in rows:
        k=r["step"]
        count=r["encodes"]
        flag=int(j.endswith("C") if route is None else route(j,k))
        check(r["meter"]==meter and r["wire"]==flag and r["series"]==r["dense"]==1 and
              r["compared"]==r["probes"]==0 and r["cuts"]==count and
              r["packed"]==flag*count and decoded<=r["decodes"],"backend "+str(k))
        decoded=r["decodes"]
        check(0<=r["section_ns"]<=r["encode_ns"] and r["encode_cpu"]>=0 and
              0<=r["encode_B"]<=r["alloc_B"] and r["payload"]>=50*r["records"],"clock")
        if not r["packed"]: check(not r["payload"],"unexpected bytes")
        if not (count and meter):
            check(r["encode_B"]==r["encode_cpu"]==r["section_ns"]==0,"unmetered")
        else:
            check(r["section_ns"]>0 and r["encode_B"]>0,"no meter")
        check(r["products"]==r["made"] and r["checks"]==9*int(r["made"]>0)
              and r["direct"]==r["avoided"]==r["cycled"]==r["prefix"]==r["slots"]==r["retired"]==0
              and r["projected"]==n*int(8<k<end and k%8!=0)
              and r["restored"]==n*int(k==end),"production")
        inventory(r,chunks,stacks)
    check(rows[-1]["pending"]==0 and rows[-1]["issued"]==rows[-1]["completed"] and
          sum(r["made"] for r in rows)==n*64*stacks and sum(r["added"] for r in rows)==n*64*(stacks-1),
          "drain")
    return dict(job=j,n=n,stacks=stacks,decodes=decoded,**{key:sum(r[key] for r in rows) for key in
               ("made","attempts","moved","checks","views","scans","drained","synced","turns","cuts",
                "learned","repeated","exports","items","packed","records","logical","output","payload")})


def cost(j,seq,enc,pauses):
    n=sum(t["encodes"] for t in seq)
    intervals=[e for e in enc if e["inside"] and seq[0]["step"]<=e["step"]<=seq[-1]["step"]]
    check(n==len(intervals)>0 and all(a["end_ns"]<=b["begin_ns"] for a,b in zip(intervals,intervals[1:])),"intervals")
    bounds=[overlap(e["begin_ns"],e["end_ns"],pauses) for e in intervals]
    def total(key):
        return sum(r[key] for r in seq)
    slow=[r for r in seq if r["wall_ns"]>wide.BUDGET]
    return dict(job=j,encodes=n,encode_ms=total("encode_ns")/1e6,per_cut_us=total("encode_ns")/1e3/n,
        section_ms=total("section_ns")/1e6,encode_cpu_ms=total("encode_cpu")/1e6,allocated_B=total("encode_B"),
        encoded_list_B=total("payload"),per_cut_B=round(total("encode_B")/n,2),
        gc_min_ms=sum(b[0] for b in bounds)/1e6,gc_max_ms=sum(b[1] for b in bounds)/1e6,
        slow_with_encode=sum(r["encodes"]>0 for r in slow),
        slow_without_pause=sum(not r["possible"] for r in slow),
        slow_outside_interval=sum(r["wall_ns"]-r["encode_ns"]>wide.BUDGET for r in slow))


def tables(root,exp,detail=None,pool=True):
    result=defaultdict(list)
    pools=defaultdict(list)
    jobs=prior.driver(exp)
    costs=json.loads((root/"runs/manifest.json").read_text())["extra"]
    large=exp.CHUNKS>16
    with patch.object(d.batch,"annotate",exp.annotate):
        for j,c,rows,clock,enc,gc,setup in history.read(root,jobs):
            pauses=list(history.clocks(clock,gc))
            if large:
                # Verify all physical and logical counts here. 143's check assumes one tree per BE.
                with patch.object(wide,"inventory",lambda t:inventory(t,exp.CHUNKS,c[1])):
                    wide.overlay(rows,enc,pauses)
            else:
                history.overlay(rows,enc,pauses)
            result["work"].append(audit(rows,c,j,exp.CHUNKS,getattr(exp,"route",None)))
            stop=1001 if large else 12281
            seq=rows[121:stop]
            info,wins,_=history.measure(j,rows,c[0],121,stop,setup)
            result["summary"].append(dict(**info,max_writes=max(r["outstanding"] for r in seq)))
            result["windows"].extend(wins)
            result["encoding"].append(cost(j,seq,enc,pauses))
            result["busiest"].append(busiest(j,seq))
            peak,end,recovery=window(seq)
            streak,lag=wide.debt(seq)
            press=wide.pressure(seq,rows[stop])
            check(lag==end and peak/1e6==press["peak_lag_ms"],"budget")
            result["capacity"].append(dict(job=j,lines=c[0],**press,streak=streak,end_ms=end/1e6,
                longest_debt=recovery,rolling=sum(sum(t["wall_ns"] for t in seq[i:i+20])>20*wide.BUDGET
                    for i in range(len(seq)-19)),issued=rows[-1]["issued"],completed=rows[-1]["completed"],
                target=len(enc),peak_writes=max(t["outstanding"] for t in rows)))
            a,b=costs[j]["costs"]
            result["charged"].append(dict(job=j,cert_ms=a[-1]/1e6,release_ms=b[-1]/1e6,
                charged_us=(sum(t["wall_ns"] for t in rows)+setup)/1e3/len(rows),**prev.stats(rows)))
            for name,part in (("all",seq),("delivery",[r for r in seq if r["made"]]),
                             ("ordinary",[r for r in seq if not r["made"]]),
                             ("encode",[r for r in seq if r["encodes"]]),
                             ("no_encode",[r for r in seq if not r["encodes"]])):
                result["parts"].append(dict(job=j,part=name,**prev.stats(part)))
                if pool: pools[j[-1],name].extend(part)
            result["edges"].extend(dict(job=j,**{field:r[field] for field in ("step","saves","encodes","wall_ns",
                "encode_ns","section_ns","encode_B","blocks_ns","made","added","possible","issued","completed")})
                for r in seq if r["wall_ns"]>wide.BUDGET or r["saves"] or r["step"]%512 in (0,504))
            if detail: detail(result,j,c,rows,seq,enc,pauses)
    for (arm,part),sample in pools.items():
        result["pooled"].append(dict(arm=arm,part=part,**prev.stats(sample)))
    return result


def report(root,out):
    result=tables(root,d)
    indexed={r["job"]:r for r in result["summary"]}
    for j,row in indexed.items():
        if j.endswith("P"):
            for arm in "UC":
                test=indexed[j[:-1]+arm]
                result["pairs"].append(dict(pair=j[:-1],versus=arm,**{k:round(row[k]-test[k],3)
                    for k in ("mean_us","p50_us","p95_us","p99_us","cpu_us","alloc_B","over50")}))
    write(result,out)


if __name__=="__main__":
    cli(report)
