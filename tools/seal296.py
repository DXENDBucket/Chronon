"""Archive the first pair of a stopped plan. Preserve the full plan and every original digest."""
import json
from pathlib import Path
import sys
from resume296_runs import JOBS,lab,sources


def seal(cache,path):
    raw=(cache/"state.json").read_bytes()
    m=json.loads(raw)
    assert m["sources"]==sources() and m["jobs"]==JOBS and list(m["clients"])==JOBS[:2]
    assert lab.manifest(path)==m["files"]
    m["planned"]=m["jobs"]
    m["jobs"]=m["jobs"][:2]
    with (path/"manifest.json").open("x",encoding="utf8",newline="\n") as output:
        json.dump(m,output,indent=2)
        output.write("\n")


if __name__=="__main__":seal(*map(Path,sys.argv[1:]))
