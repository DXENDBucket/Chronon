"""Replay the entire unmodified decision stream and verify the exact cache, including transitions."""
from collections import defaultdict
import near230_runs as d
import witness226_report as prev
from cover219_report import check,cli,write,read
from witness226_report import r


def one(path,j):
    lines=(path/(j+"-near.txt")).read_text().splitlines()
    check(sorted(s for s in lines if s.startswith("NEAR"))==
          sorted(["NEAR class "+name+" verify" for name in ("aqb","bsr","aqv","aqs","aqo","aqw")]+
                 ["NEAR measured verify"]),"installation")
    rule="false" if j in ("3T","4T") else "true"
    check(any(d.RULE in s and s.endswith(rule) for s in lines),"rule")
    if j=="4T": check(any("[-7, 0]" in s for s in lines),"force loading")
    result,rows,moves=prev.one(path,j,d.prev.PATHS["2T" if j in ("3T","4T") else j])
    cache=read(path/(j+"-near230.csv.gz"))
    for t,c in zip(rows,cache,strict=True):
        check(t["step"]==c["step"] and c["calls"]==t["graph_pass"]==c["comparisons"] and
              0<=c["hits"]<=c["calls"] and c["rejected"]==0,"comparison")
        t.update(c)
    return result,rows,moves


def report(root,out):
    path=root/"runs"
    tables=defaultdict(list)
    files=r.names(d.JOBS)+[j+s for j in d.JOBS for s in
        ("-profile.txt","-points226.bin.gz","-events226.csv.gz","-issued.csv","-witness.txt",
         "-near.txt","-near230.csv.gz")]
    r.metadata(path,files,d.JOBS,d.sources())
    tables["stock"].append(r.prev.old.seed(path))
    for j in d.JOBS:
        result,rows,moves=one(path,j)
        r.summarize(tables,j,result,default_space=False)
        tables["trace"].extend(rows)
        tables["moves"].extend(moves)
        for w in range(6):
            window=rows[128*w:128*(w+1)]
            tail=window[-32:]
            tables["windows"].append(dict(job=j,window=w,
                **{k:sum(s[k] for s in window) for k in (
                    "tests","calls","hits","comparisons","invalidations","membership","promote","demote","ready",
                    "source","graph_reject","miss_without_graph","writes","miss_per_player")},
                **{k+"_tail":sum(s[k] for s in tail)/32 for k in (
                    "spectator","candidate","asked","inhabited","simulated","west","forced","edge","draws")},
                patterns=len({tuple(s[k] for k in ("simulated","west","forced","edge","spectator")) for s in tail})))
    write(tables,out)


if __name__=="__main__":
    cli(report)
