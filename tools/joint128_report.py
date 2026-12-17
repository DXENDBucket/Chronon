"""Full workload accounting. Attribute neither improvement nor regressions to a single change."""
import batch107_report as history
import depth122_report as old
import joint128_runs as d
from joint128_runs import lab,check
from off92_report import write,cli,stats


def keys(step,supplied):
    # A complete source stack arrives every 512 ticks. Step -1 is before the first pull.
    pulls=max(0,min(1536,step//8+1))
    made=max(0,min(1536,step//8-1))
    stock=supplied-pulls
    check(0<=stock<=64,"refill phase")
    inputs=[stock,int(0<=step<12288),int(8<=step<12296)]
    output=[64]*(made//64)+[made%64]
    entries=[(item,n) for item,group in enumerate((inputs,output)) for n in group if n]
    return len(entries)*3840,len(set(entries))


def inventory_check(row):
    k=row["step"]
    supplied=64*min(24,1+k//512)
    before=keys(k-1,supplied)
    after=keys(k,supplied)
    n=row["encodes"]
    # Encoding occurs in the serial server between turns, not in the middle of one station.
    expected={(a*before[0]+(n-a)*after[0],a*before[1]+(n-a)*after[1]) for a in range(n+1)}
    check((row["learned"]+row["repeated"],row["learned"]) in expected,"actual stack and key count "+str(k))


def verify(rows):
    seen=0
    for r in rows:
        k=r["step"]
        projected=61440 if 8<k<12288 and k%8 else 0
        restored=61440 if 16<=k<=12288 and k%8==0 else 0
        check((r["projected"],r["restored"])==(projected,restored),"interval "+str(k))
        n=r["encodes"]
        check(r["cuts"]==n and (0<r["learned"]<=128*n and r["repeated"]>0 if n else
              r["learned"]==r["repeated"]==0),"accounting "+str(k))
        seen+=n
    check(seen>0,"no encoding")


def report(root,out):
    tables=history.tables(root,d)
    comparison=[]
    parts=[]
    modes=[]
    strata=[]
    for source,driver in ((d.prior.EXP,d.prior),(root,d)):
        (j,config,rows,clock,enc,gc,setup),=history.read(source,driver)
        history.overlay(rows,enc,list(history.clocks(clock,gc)))
        end=rows[-1]
        check(sum(r["saves"] for r in rows)==2 and end["issued"]==end["completed"] and
              end["failed"]==0 and end["pending"]==0,"lifecycle")
        if driver==d:
            verify(rows)
            for row in rows:
                if row["encodes"]:
                    inventory_check(row)
            modes=[dict(job=j,**{k:sum(r[k] for r in rows) for k in
                ("projected","restored","repeated","learned","cuts","slots","made")})]
        tails=old.classify(list(old.features(rows)))
        strata.extend(dict(job=j,**row) for row in tails["summary"])
        for period,seq in (("formal",rows[121:12281]),("first",rows[121:6201]),("last",rows[6201:12281])):
            comparison.append(dict(job=j,period=period,**stats(seq),
                encoded=sum(r["encodes"] for r in seq),encoding_ms=sum(r["encode_ns"] for r in seq)/1e6,
                slow_encode=sum(r["encodes"]>0 and r["wall_ns"]>50_000_000 for r in seq),
                debt_peak_writes=max(r["outstanding"] for r in seq)))
        parts.extend(dict(job=j,**layer) for layer in old.layers(rows,1))
    write(dict(**tables,comparison=comparison,layers=parts,work=modes,strata=strata),out)
    reference=history.tables(d.prior.EXP,d.prior)
    by_run=[reference,tables]
    layers=[dict(row,hint=int(row["job"] in d.JOBS)) for row in parts]
    chart=old.render([r["summary"][0] for r in by_run],[r["windows"] for r in by_run],layers)
    changes=[
        ("实测 108 + 122","实测 122 + 128"),
        ("输出桶越满，<span>同刻交付要花多久？","连续生产时，<span>保存还会拖慢多少刻？"),
        ("<option>本层区块编码","<option selected>本层区块编码"),
        ("108　从头查找","122　满槽跳过"),
        ("122　跳过已证实的满槽","128　另加区间与物品复用"),
        ('labels=["108","122"]','labels=["122","128"]'),
        ("第 122 轮跳过 ","第 128 轮跳过 "),
        ('<a href="../120/README.md">第 120 轮</a>另用相同物品数、不同空槽位置做交替对照。',
         '<a href="../124/README.md">单独测存档复用</a>　<a href="../126/README.md">单独测区间</a>'),
        ("第 122 轮报告","第 128 轮报告"),
        ('href="budgets.csv">预算推算','href="comparison.csv">前后半段'),
        ('href="../../docs/stage-92-122.md">阶段总结','href="../122/README.md">参照报告')]
    (out/"latency.html").write_text(d.ref.replace(chart,changes),encoding="utf8",newline="\n")


if __name__=="__main__":
    cli(report)
