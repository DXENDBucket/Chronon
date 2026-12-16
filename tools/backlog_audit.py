"""Compare the count and age conditions on archived sequences of twelve save batches."""
import csv
import json
from statistics import median

from deadline_report import require
from queue_report import read
from lab import ROOT, digest

ARCHIVES=(20,22,23,24,25,26)


def replay(ws,size):
    """Independent sweep of the original half-open request lifetimes. No FIFO assumption."""
    require(len(ws)==12*abs(size) and {x["row"] for x in ws}==set(range(12)),"twelve batches")
    require(all(x["request"]<x["done"] for x in ws),"missing completion")
    starts=[]
    widths=[]
    for row in range(12):
        requests=[x["request"] for x in ws if x["row"]==row]
        widths.append(len(requests))
        starts.append(min(requests))
        if row:
            require(starts[-1]>prev_end,"interleaved batches")
        prev_end=max(requests)
    require(widths==([40,8]*6 if size==-24 else [size]*12),"batch size")
    counts=[]
    ages=[]
    for row,t in enumerate(starts):
        pending=[x["request"] for x in ws if x["row"]<row and x["done"]>t]
        counts.append(len(pending))
        ages.append(t-min(pending,default=t))

    events=sorted([(x["request"],1) for x in ws]+[(x["done"],-1) for x in ws])
    pending=0
    floor=len(ws)
    for t,change in events:
        pending+=change
        if starts[6]<=t<starts[11]:
            floor=min(floor,pending)
    delta=median(counts[-4:])-median(counts[:4])
    age_delta=median(ages[-4:])-median(ages[:4])
    count_growth=floor>0 and delta>=abs(size)
    return dict(delta=delta,age_delta=age_delta,late_floor=floor,growing=int(count_growth and age_delta>0),
                count_growth=int(count_growth),count_only=int(count_growth and age_delta<=0),
                last_prior=counts[-1],median_gap=median(b-a for a,b in zip(starts,starts[1:])),
                first_gap=starts[1]-starts[0],max_age_before=max(ages),
                rises=sum(a<b for a,b in zip(counts,counts[1:])),after_seventh=counts[-1]-counts[6])


def audit(number,root,windows):
    manifest=json.loads((root/"manifest.json").read_text())["files"]
    files={name for name in manifest if "/writes" in name}
    require(len(files)==len(windows) and files=={f'{w["fork"]}/writes{w["phase"]}.csv' for w in windows},
            "missing window in queue replay")
    for w in windows:
        name=f'{w["fork"]}/writes{w["phase"]}.csv'
        require(digest(root/name)==manifest[name],"archived write trace changed")
        result=replay(read(root/name),w["size"])
        for k in ("delta","age_delta","late_floor","growing","last_prior"):
            require(float(w[k])==result[k],f"inconsistent {k} in experiment {number} {name}")
        yield dict(experiment=number,fork=w["fork"],phase=w["phase"],size=w["size"],**result)


def history(root,windows):
    records=[]
    for number in ARCHIVES:
        folder=ROOT/"experiments"/str(number)
        # Preserve the experiment-specific full and fractional columns, compare only shared fields.
        with (folder/"windows.csv").open(newline="") as src:
            old=[{k:int(v) if k in ("fork","phase","size") else v for k,v in r.items()} for r in csv.DictReader(src)]
        records.extend(audit(number,folder/"runs",old))
    records.extend(audit(27,root,windows))
    return records
