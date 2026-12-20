"""Replay real game-time command receipts against the same wave, inventory and restart oracles."""
from qa_pointer import sources_match
from collections import defaultdict
import json
import re
import fixed257_runs as d
from play248_report import check,cli,relay,status,write


def fixed(lines,script):
    result={}
    marks=[]
    wave=None
    base=None
    for line in lines:
        if line.startswith("LIVE pipes="):wave=relay.numbers(line)[0]
        if not line.startswith("FIXED "):continue
        _,key,zero,start,end=line.split()
        if base is None:base=int(zero)
        t=int(start)
        check(int(zero)==base and start==end and wave==t//8*8 and key not in result,"world time "+line)
        result[key]=t
        marks.append((t-base,key))
    check(marks==[(int(a),b) for a,b,_ in (x.split(" ",2) for x in script.splitlines())],"missing action")
    return base,result


def report(root,out):
    path=root/"runs"
    meta=json.loads((path/"manifest.json").read_text())
    files=d.lab.manifest(path)
    del files["manifest.json"]
    check(sources_match(meta["sources"],d.sources()) and meta["files"]==files and meta["flags"]==d.lab.FLAGS,"trial integrity")
    data=path/"data"
    ref=d.EXP.parent/"254/runs/relay/data"
    origin=json.loads((ref/"manifest.json").read_text(encoding="utf8"))
    if meta["replay254"]:
        check(meta["server"]==origin["server"]["chronon.jar"] and all(v==origin["files"].get(k)
              for k,v in d.lab.manifest(data).items() if k.startswith("hold")),"different hold")
    hold=relay.receipt(relay.arrays(data/"hold.dat"))
    check(hold[:3]==(4,0,1),"first payment")
    relay.disk(data,"hold",hold)
    tables=defaultdict(list)
    image=last=zero=None
    for group,arm in d.SCHEDULE:
        key=group+"_"+arm
        lines=(data/(key+".txt")).read_text(encoding="ascii").splitlines()
        schedule=(path/(key+".cmds")).read_text(encoding="ascii")
        check(schedule==d.script(group,arm),"command list")
        log=(path/(key+".log.txt")).read_text(encoding="ascii").splitlines()
        check([s for s in log if s.startswith("LIVE ")]==
              [s for s in lines if s.startswith(("LIVE move=","LIVE pipes=","LIVE relay="))],"wave join")
        base,t=fixed(log,schedule)
        if zero is None:zero=base
        check(base==zero and (not meta["replay254"] or zero==224),"starting wave")
        check(log.count("[Server] PREVIEW_if")+log.count("[Server] PREVIEW_unless")==1,"visibility")
        activity=relay.events(lines,arm,hold)
        last=activity["paid"]
        state=relay.disk(data,key,last)
        if image is None:image=state
        check(image==state,"different warehouse")
        history={int(v[10:].split(",")[0]):v.split(",")[-1] for v in lines if v.startswith("LIVE move=")
                 and v[10:].split(",")[1]=="6"}
        check(min(history)==base,"wave origin")
        cut=min(k for k,v in history.items() if v=="CUT")
        slate,stone=[v[0] for v in activity["credit"]]
        check(slate>t["repair"] and stone>t["stone"] and last[-1]==stone,"write before command")
        tables["timeline"].append(dict(job=key,add=t["east"],repair=t["repair"],switch=t["stone"],
                  drop=t["drop"],preview=int("[Server] PREVIEW_if" in log),cut=cut,slate=slate,stone=stone,
                  receipt=last[-1],reads=activity["reads"],first=activity.get("first_ns",-1),
                  after=max(v[0] for v in activity["unloaded"])-t["drop"],
                  **{f"w{i}":history[base+i] for i in range(0,73,8)}))
        for s in lines:
            if s.startswith("LIVE reply observe=6 "):
                q=dict(x.split("=") for x in s.split()[2:])
                tables["observed"].append(dict(job=key,**{k:q[k] for k in
                   "req tick wave loaded now state fresh stock paid".split()}))
        flag=path/(key+".status")
        if group=="plain":
            check(not flag.exists(),"extra gate")
        else:
            costs=status(flag.read_text())
            costs["await_ns"]=costs.pop("spin_ns")
            tables["notification"].append(dict(job=key,**costs))
    lines=(data/"confirm.txt").read_text(encoding="ascii").splitlines()
    cold=relay.events(lines,"confirm",last)
    check(cold["paid"]==last and relay.disk(data,"confirm",last)==image,"restart after lease")
    tables["cold"].append(dict(winner=last[0],receipt=last[3],credits=len(cold["credit"]),
                               unloads=len(cold["unloaded"]),waves=cold["waves"]))
    write(tables,out)


if __name__=="__main__":cli(report)
