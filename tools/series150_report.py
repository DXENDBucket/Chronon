"""Same original time boundaries, account actual host and series operations separately."""
from unittest.mock import patch
import series150_runs as d
import series149_report as previous
from series149_report import high,history,prior,check,write,cli,prev,full,pairs

wide=high.wide


def tables(root,driver,large=True):
    work=[]
    parts=[]
    pooled=[]
    groups={}
    spans=[]
    busy=[]
    splits=[]
    matched=[]
    sample={}
    with patch.object(d.batch,"annotate",driver.annotate),patch.object(history,"overlay",
            wide.overlay if large else history.overlay):
        raw=history.tables(root,prior.driver(driver))
        for j,c,rows,clock,enc,gc,_ in history.read(root,prior.driver(driver)):
            history.overlay(rows,enc,list(history.clocks(clock,gc)))
            work.append(getattr(driver,"verify",previous.verify)(rows,c,j,driver.CHUNKS))
            stop=len(rows)-32 if large else 12281
            check(stop==(1001 if large else 12281),"formal end")
            seq=sample[j]=rows[121:stop]
            for part,subset in (("all",seq),("delivery",[r for r in seq if r["made"]]),
                     ("ordinary",[r for r in seq if not r["made"]])):
                parts.append(dict(job=j,part=part,**prev.stats(subset)))
                groups.setdefault((j[-1],part),[]).extend(subset)
            busy.append(high.busiest(j,seq))
            splits.extend(wide.breakdown(j,seq))
            debt,lag=wide.debt(seq)
            spans.append(dict(job=j,overloaded=debt,end_lag_ms=lag/1e6,
                rolling=sum(sum(r["wall_ns"] for r in seq[i:i+20])>20*wide.BUDGET for i in range(len(seq)-19)),
                **wide.pressure(seq,rows[stop]),refill_ms=rows[512]["wall_ns"]/1e6,
                completed=sum(r["made"] for r in seq),target_encodes=len(enc),
                all_writes=rows[-1]["issued"],completed_writes=rows[-1]["completed"],
                slow_with_encoding=sum(r["wall_ns"]>wide.BUDGET and r["encodes"]>0 for r in seq)))
    for (arm,part),rows in groups.items():
        pooled.append(dict(arm=arm,part=part,**prev.stats(rows)))
    for j,p in sample.items():
        if j.endswith("P") and j[:-1]+"C" in sample:
            b=sample[j[:-1]+"C"]
            check(len(p)==len(b) and all((x["step"],x["made"],x["order"],x["added"])==
                  (y["step"],y["made"],y["order"],y["added"]) for x,y in zip(p,b)),"paired load")
            for label,accept in (("all",lambda x:True),("steady",lambda x:x["step"]%512!=504),
                                 ("depletion",lambda x:x["step"]%512==504)):
                take=[i for i,(x,y) in enumerate(zip(p,b)) if x["made"] and high.clean(x) and high.clean(y) and accept(x)]
                if not take: continue
                for arm,rows in (("P",p),("C",b)):
                    clean=[rows[i] for i in take]
                    matched.append(dict(pair=j[:-1],scope=label,arm=arm,**prev.stats(clean),
                        blocks_over=sum(t["blocks_ns"]>wide.BUDGET for t in clean)))
    return dict(**raw,parts=parts,pooled=pooled,work=work,groups=splits,capacity=spans,
                busiest=busy,charged=list(full(root,raw)),pairs=pairs(dict(parts=parts)),matched=matched)


def report(root,out):
    write(tables(root,d),out)


if __name__=="__main__":
    cli(report)
