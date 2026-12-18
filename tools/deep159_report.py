"""Read the completed region records independently; retain timing from both natural saves."""
import json
import deep159_runs as d
import deep145_report as depth
from blast158_report import tables,cost,write,cli,check,prev


def detail(out,j,c,rows,seq,enc,pauses):
    check(sum(t["saves"] for t in rows)==sum(t["saves"] for t in seq)==2,"natural saves")
    for t in rows:
        check(0<=t["submit_ns"]<=t["wall_ns"] and 0<=t["latest_ns"]<=t["barrier_ns"]<=t["wall_ns"] and
              t["barrier_cpu"]>=0 and min(t["entered"],t["left"],t["completions"],t["oldest_ns"])>=0,"barrier")
        if not t["saves"]:
            check(t["barrier_ns"]==t["barrier_cpu"]==t["entered"]==t["left"]==t["oldest_ns"]==
                  t["completions"]==0,"spurious barrier")
            continue
        check(t["saves"]==1 and t["barrier_ns"]>0,"save duration")
        out["saves"].append(dict(job=j,step=t["step"],wall_ms=t["wall_ns"]/1e6,
            cpu_ms=(t["cpu1"]-t["cpu0"])/1e6,encodes=t["encodes"],possible=t["possible"],
            barrier_ms=t["barrier_ns"]/1e6,barrier_cpu_ms=t["barrier_cpu"]/1e6,
            entered=t["entered"],left=t["left"],completions=t["completions"],
            oldest_ms=t["oldest_ns"]/1e6,last_callback_ms=t["latest_ns"]/1e6,
            submit_ms=t["submit_ns"]/1e6))
    for index,part in enumerate((seq[:6080],seq[6080:]),1):
        out["halves"].append(dict(job=j,half=index,submit_ms=sum(t["submit_ns"] for t in part)/1e6,
                                  **prev.stats(part)))
        out["intervals"].append(dict(half=index,**cost(j,part,enc,pauses)))
    for depth_index in range(24):
        begin=16+depth_index*512
        part=rows[begin:begin+512]
        due=[r for r in part if r["made"]]
        check(len(due)==64 and sum(t["made"] for t in due)==64*c[0],"layer")
        out["layers"].append(dict(job=j,full=depth_index,deliveries=len(due),
            encodes=sum(t["encodes"] for t in part),encode_ms=sum(t["encode_ns"] for t in part)/1e6,
            allocated=sum(t["encode_B"] for t in part),list_B=sum(t["payload"] for t in part),
            physical_slots=sum(t["items"] for t in part),published_slots=sum(t["output"] if t["wire"] else
                t["items"] for t in part),slow=sum(t["wall_ns"]>50_000_000 for t in part)))
    for subset,data in (("all",seq),("delivery",[t for t in seq if t["made"]])):
        out["frontier"].extend(dict(job=j,subset=subset,**r) for r in depth.encoding_frontier(data))


def report(root,out):
    data=tables(root,d,detail)
    path=root/"final"
    meta=json.loads((root/"runs/manifest.json").read_text())
    slots=depth.previous.d.SLOTS
    check(set(meta["final"])=={f"{j}-{i}.bin" for j in d.JOBS for i in slots} and
          d.lab.manifest(path)==meta["final"],"final inputs")
    for job in d.JOBS:
        for i in slots:
            data["final"].append(dict(job=job,**depth.previous.disk((path/f"{job}-{i}.bin").read_bytes(),i)))
    write(data,out)


if __name__=="__main__":
    cli(report)
