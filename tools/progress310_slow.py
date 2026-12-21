"""Enable both instrumentation templates without altering any completed 310 input."""
import json
from pathlib import Path
from unittest.mock import patch
import progress310_runs as d

original=d.client


def client(src,j):
    if d.slow(j) and d.detailed(j):
        declaration="    static PrintWriter events,lag;"
        d.base.check(src.count(declaration)==1,"split slow receiver fields")
        src=src.replace(declaration,"    static PrintWriter events;\n    static PrintWriter lag;")
    return original(src,j)


def extra():
    return {Path(__file__).relative_to(d.lab.ROOT).as_posix():d.lab.digest(Path(__file__))}


if __name__=="__main__":
    a=d.base.args(d.JOBS)
    file=a.output.parent/"extension.json"
    data=json.dumps(dict(jobs=["8BM","9BM"],sources=extra()),indent=2)+"\n"
    file.parent.mkdir(exist_ok=True,parents=True)
    if file.exists():d.base.check(file.read_text(encoding="ascii")==data,"extension changed")
    else:file.write_text(data,encoding="ascii",newline="\n")
    d.pointer.agent()
    with patch.object(d,"client",client):
        d.base.collect(a,d.JOBS,d.sources,d.instrument,d.sample)
