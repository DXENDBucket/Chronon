"""Combine the wide-run deadline checks with the real final slot audit from 135."""
import json
import deep155_runs as d
import deep145_report as depth
from stream154_report import cli,write,check,check_work,driver,extra,patch,history,prior


def verify(rows,c,j,chunks):
    return check_work(rows,c,j,chunks,series=False)


def report(root,out):
    drv=driver(d,verify)
    result=extra(root,drv,False)
    path=root/"final"
    info=json.loads((root/"runs/manifest.json").read_text())
    slots=depth.previous.d.SLOTS
    check(set(info["final"])=={f"{j}-{i}.bin" for j in d.JOBS for i in slots}
          and d.lab.manifest(path)==info["final"],"final inputs")
    disk=[]
    saves=[]
    frontier=[]
    budget=[]
    halves=[]
    layers=[]
    with patch.object(d.batch,"annotate",d.annotate):
        for j,c,rows,clock,enc,gc,_ in history.read(root,prior.driver(drv)):
            history.overlay(rows,enc,list(history.clocks(clock,gc)))
            seq=rows[121:12281]
            check(sum(r["saves"] for r in seq)==2,"saves")
            for t in seq:
                if not t["saves"]: continue
                k=t["step"]
                earlier=rows[k-1]
                saves.append(dict(job=j,step=k,wall_ms=t["wall_ns"]/1e6,cpu_ms=(t["cpu1"]-t["cpu0"])/1e6,
                    blocks_ns=t["blocks_ns"],possible=t["possible"],encodes=t["encodes"],
                    before_issued=earlier["issued"],before_done=earlier["completed"],
                    after_issued=t["issued"],after_done=t["completed"],
                    mean_without_this_ms=sum(v["wall_ns"] for v in seq if v is not t)/1e6/(len(seq)-1)))
            for r in rows:
                depth.exports(r)
            times=sorted((e["begin_ns"],e["end_ns"]) for e in enc if e["inside"])
            check(all(x[1]<=y[0] for x,y in zip(times,times[1:])),"overlap")
            for k in slots:
                disk.append(dict(job=j,**depth.previous.disk((path/f"{j}-{k}.bin").read_bytes(),k)))
            layers.extend(dict(job=j,**r) for r in depth.layers(rows,True))
            budget.extend(dict(job=j,**v) for v in depth.budgets(seq))
            for name,part in (("all",seq),("delivery",[r for r in seq if r["made"]]),
                              ("ordinary",[r for r in seq if not r["made"]])):
                frontier.extend(dict(job=j,subset=name,**v) for v in depth.encoding_frontier(part))
            for h,part in enumerate((seq[:6080],seq[6080:]),1):
                halves.append(dict(job=j,half=h,**history.stats(part),
                    encoding_ms=sum(r["encode_ns"] for r in part)/1e6,
                    slow_with_encoding=sum(r["encodes"]>0 and r["wall_ns"]>50_000_000 for r in part)))
    write(dict(**result,final=disk,frontier=frontier,budgets=budget,layers=layers,halves=halves,save_ticks=saves),out)


if __name__=="__main__":
    cli(report)
