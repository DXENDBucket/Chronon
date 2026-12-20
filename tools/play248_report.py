"""Reapply both unchanged Demo 12 acceptance suites, then inspect activation separately."""
from qa_pointer import sources_match
from collections import defaultdict
from contextlib import redirect_stdout
import io
import json
import play248_runs as d
import client12_report as play
import relay237_report as relay
from handoff246_report import cli,check,write

FIELDS="feedback early margin already joined miss early_ok margin_ok already_ok joined_ok miss_ok checks ok spin_ns max_ns lost".split()


def status(line):
    parts=line.strip().split(",")
    check(parts[:5]==["true","true","false","8","3"],"disabled or missing agent")
    v=dict(zip(FIELDS,map(int,parts[5:]),strict=True))
    check(min(v.values())>=0 and v["checks"]>0 and v["checks"]>=v["ok"] and v["spin_ns"]>=v["max_ns"],"counters")
    check(v["feedback"]==sum(v[k] for k in FIELDS[1:6])+v["lost"],"feedback")
    check(all(v[k]>=v[k+"_ok"] for k in FIELDS[1:6]) and sum(v[k] for k in FIELDS[6:11])<=v["ok"],"poll")
    return v


def verify(tables,path,mode):
    meta=json.loads((path/"manifest.json").read_text(encoding="ascii"))
    files=d.lab.manifest(path)
    del files["manifest.json"]
    check(meta["mode"]==mode and sources_match(meta["sources"],d.sources()) and meta["files"]==files and
          meta["server_stages"]==d.STAGES[mode],"source, stages or data")
    for stage in d.STAGES[mode]:
        row=status((path/(stage+".status")).read_text(encoding="ascii"))
        tables["boots"].append(dict(mode=mode,stage=stage,**row))
    with redirect_stdout(io.StringIO()):
        data=(play if mode=="play" else relay).verify(path/"data")
    if mode=="play":
        for stage,v in data.items():
            tables["handlers"].append(dict(stage=stage,first_ns=v["firstHandlerNs"],**v["repeatHandlerNs"]))
            for key,a in v["arrival"].items():
                tables["arrivals"].append(dict(name=key,**a))
    else:
        rows=(path/"data/resume.txt").read_text(encoding="ascii").splitlines()
        tables["wave"].append(dict(stage="resume",tick=relay.prev.intermediate(rows)))


def report(root,out):
    tables=defaultdict(list)
    for mode in d.STAGES:verify(tables,root/"runs"/mode,mode)
    write(tables,out)


if __name__=="__main__":cli(report)
