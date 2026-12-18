"""Compare every charged turn and inventory mutation under the three exact rectangles."""
from collections import defaultdict
import expand167_runs as d
from expand167_repeat import High
from mutate166_report import tables,detail,charges,write,cli,check,prev


def report(root,out):
    data=defaultdict(list)
    cells=defaultdict(list)
    high={}
    def observe(result,j,c,rows,seq,enc,pauses):
        detail(result,j,c,rows,seq,enc,pauses)
        charges(result,j,c,rows,seq)
        cells[c[0],j[-1]].extend(seq)
        if c[0]==311296:
            high[j]={r["step"]:r for r in seq if r["made"] and r["step"]%512 not in (0,504)
                     and not r["possible"] and not r["encodes"] and not r["saves"]}
    for folder,trial in [*((str(n),d.Trial(n)) for n in d.COUNTS),("repeat",High())]:
        with trial.LAYOUT(),d.wide.layout(),d.wide.old.rectangle():
            result=tables(root/folder,trial,observe,False)
        for key,rows in result.items():
            data[key].extend(rows)
    for (n,arm),seq in cells.items():
        data["groups"].append(dict(n=n,arm=arm,**prev.stats(seq)))
    common=sorted(set.intersection(*(set(part) for part in high.values())))
    check(len(high)==6 and common,"intersection")
    for j,items in high.items():
        data["matched"].append(dict(job=j,**prev.stats([items[k] for k in common])))
    write(data,out)


if __name__=="__main__":
    cli(report)
