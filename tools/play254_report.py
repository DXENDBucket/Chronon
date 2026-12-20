"""Reapply the independent acceptance oracles, confirm the gate was active before and after reboot."""
from collections import defaultdict
from unittest.mock import patch

import play248_report as prev
import play254_runs as d
from play248_report import cli,check,write


def traces(tables,path):
    # The original oracle deliberately omits the timestamped receipt from its equal-image check.
    # Keep the absolute dates of the first different readiness wave and the two transfers.
    history=[]
    for arm in prev.relay.d.ARMS:
        lines=(path/(arm+".txt")).read_text(encoding="ascii").splitlines()
        moves={}
        paid=[]
        for line in lines:
            if line.startswith("LIVE move="):
                fields=line[10:].split(",")
                if fields[1]=="6":moves[int(fields[0])]=fields[-1]
            if line.startswith("LIVE dispatch="):
                row=prev.relay.numbers(line)
                if row[1]==6 and row[10]>0:paid.append((row[0],row[9],row[10]))
        check([(p,i) for t,p,i in paid]==[(4,2),(0,1)],"transfer history")
        receipt=prev.relay.receipt(prev.relay.arrays(path/(arm+".dat")))
        check(receipt[-1]==paid[-1][0],"persisted time")
        cut=min(t for t in moves if moves[t]=="CUT")
        opened=min(t for t in moves if moves[t]=="OPEN")
        tables["visits"].append(dict(arm=arm,first=min(moves),cut=cut,opened=opened,
            slate=paid[0][0],stone=paid[1][0],after_cut=paid[1][0]-cut,receipt=receipt[-1]))
        history.append(moves)
    for t in sorted(set.union(*(set(x) for x in history))):
        tables["readiness"].append(dict(tick=t,**{arm:events.get(t,"-") for arm,events in
                                                zip(prev.relay.d.ARMS,history,strict=True)}))


def report(root,out):
    tables=defaultdict(list)
    with patch.object(prev.d,"sources",d.sources):
        for mode in d.STAGES:prev.verify(tables,root/"runs"/mode,mode)
    for row in tables["boots"]:
        row["await_ns"]=row.pop("spin_ns")
        if row["mode"]=="play":
            check(row["joined"]>0 and row["await_ns"]>0,"inactive visit")
    traces(tables,root/'runs/relay/data')
    write(tables,out)


if __name__=="__main__":cli(report)
