"""Instrumented totals include nested timing overhead. Never subtract them from control times."""
from statistics import mean
import json
import stride94_runs as d
import off92_report as ref
from off92_report import check,write,cli


def breakdown(rows):
    def us(field):
        return round(mean(r[field]/r["msites"]*61440 for r in rows)/1000,3)
    m,h,p,q,clock=[us(k) for k in ("m_ns","h_ns","push_ns","pull_ns","clock_ns")]
    b=round(mean(r["blocks_ns"] for r in rows)/1000,3)
    return dict(ticks=len(rows),sites=sum(r["msites"] for r in rows),blocks_us=b,press_us=m,hopper_us=h,
                push_us=p,pull_us=q,misc_hopper_us=round(h-p-q,3),two_clocks_us=clock,
                outside_us=round(b-m-h,3),outside_negative=sum(
                (r["m_ns"]+r["h_ns"])*61440>r["blocks_ns"]*r["msites"] for r in rows))


def report(root,out):
    meta,data=ref.read(root,d)
    prior=json.loads((d.old.EXP/"runs/manifest.json").read_text())
    check(meta["jars"]["P"]==prior["jars"]["C"]!=meta["jars"]["C"],"control")
    results=ref.analyze(meta,data,enabled="PC")
    parts=[]
    for j,(rows,_) in data.items():
        if j.endswith("C"):
            for due in (0,1):
                sample=[r for r in rows[ref.LO:ref.HI] if bool(r["made"])==due]
                parts.append(dict(job=j,due=due,**breakdown(sample)))
    write(dict(**results,parts=parts),out)


if __name__=="__main__":
    cli(report)
