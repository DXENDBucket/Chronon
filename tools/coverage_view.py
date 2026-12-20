"""Build a self-contained viewer for all 2,304 observer-intervention frames in 230."""
import csv,gzip,json
from pathlib import Path
from witness226_report import RECORD
from near230_runs import EXP

ROOT=EXP.parents[1]
PAGE=ROOT/"docs/coverage.html"
TEMPLATE=EXP/"viewer.html.in"


def data():
    with (EXP/"trace.csv").open(encoding="utf8") as f:
        rows={(s["job"],int(s["step"])):s for s in csv.DictReader(f)}
    unique={}
    traces=[]
    for job in ("2T","3T","4T"):
        trace=[]
        raw=gzip.decompress((EXP/"runs"/(job+"-points226.bin.gz")).read_bytes())
        it=RECORD.iter_unpack(raw)
        for step in range(1,769):
            frame=rows[job,step]
            cells=["0"]*(27*19)
            for _ in range(int(frame["candidate"])):
                n,x,z,m,*_=next(it)
                i=(z+9)*27+x+17
                if not (step==n and -17<=x<=9 and -9<=z<=9 and cells[i]=="0"):
                    raise ValueError((job,step,n,x,z))
                cells[i]=str((0,1,3,15,111).index(m)+1)
            for key,level in (("candidate","1"),("asked","2"),("inhabited","4"),("simulated","5")):
                if sum(c>=level for c in cells)!=int(frame[key]): raise ValueError(key)
            state=unique.setdefault("".join(cells),len(unique))
            trace.append([state,int(frame["spectator"]),float(frame["x"]),int(frame["draws"])])
        if next(it,None) is not None: raise ValueError("extra")
        traces.append(trace)
    return dict(frames=traces,grids=list(unique))


def render():
    template=TEMPLATE.read_text(encoding="utf8")
    if template.count("/*DATA*/")!=1: raise ValueError("template")
    return template.replace("/*DATA*/",json.dumps(data(),separators=(",",":"))).encode()


if __name__=="__main__":
    PAGE.write_bytes(render())
