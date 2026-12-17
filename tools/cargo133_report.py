"""Separate the price of direct execution from that of creating two new stacks per transfer."""
import cargo133_runs as d
import direct132_report as prior
from direct132_report import history,check,write,cli,lab


def verify(rows,config,policy):
    prior.verify(rows,config,"C")
    size,stacks,_=config
    for r in rows:
        k=r["step"]
        # At k=496 the 63rd pull leaves one item. k=504 drains the slot normally.
        eligible=(policy=="C" and 16<=k<512*stacks and k%8==0 and k%512!=504)
        check(r["cycled"]==size*eligible,"reuse at "+str(k))


def tables(root,exp):
    # Both arms use the C transition in 132. P/C here only toggle stack circulation.
    result=prior.tables(root,exp,policy=lambda j:"C")
    savings=[]
    for j,c,rows,clock,enc,gc,_ in history.read(root,prior.driver(exp)):
        verify(rows,c,j[-1])
        moved=sum(r["cycled"] for r in rows)
        savings.append(dict(job=j,cycled=moved,avoided_split=2*moved))
    index={(r["job"],r["part"]):r for r in result["parts"]}
    pairs=[]
    for (j,kind),r in index.items():
        other=j[:-1]+"P"
        if j.endswith("C") and (other,kind) in index:
            p=index[other,kind]
            pairs.append(dict(job=j,part=kind,**{k:round(p[k]-r[k],3) for k in
                         ("mean_us","p50_us","p95_us","p99_us","blocks_us","other_us","cpu_us","alloc_B","over50")}))
    return dict(**result,savings=savings,**({"pairs":pairs} if pairs else {}))


def report(root,out):
    write(tables(root,d),out)


if __name__=="__main__":
    cli(report)
