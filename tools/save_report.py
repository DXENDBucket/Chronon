"""Rebuild save timing, adjacent-tick statistics and persistence checks from raw logs."""
import argparse
import csv
import gzip
import io
import json
from collections import defaultdict
from pathlib import Path
from statistics import median

import deadlines as lab
import layout
import saves
import save_files
import save_sync
from deadline_report import FIELDS, METRICS, require, stats, write

TICKS = (6000, 12000, 20000, 28000, 36000, 44000)
ORDER = ((1,3,12), (12,3,1), (3,12,1), (1,12,3), (12,1,3), (3,1,12))
EXTRA = ("wall", "logic", "cpu", "alloc", "heap", "qin", "qout")
IO = ("submit_ns", "delay_max", "worker_ns", "last_complete", "unfinished_at_return",
      "unfinished_at_tick_end", "peak_pending", "last_tick")
STAGES = ("players", "levels", "maps", "serialize", "metadata", "file", "compress", "replace")
PREVIOUS = layout.EXP / "ticks"


def read(path):
    with path.open(newline="") as stream:
        return [{k: int(v) for k, v in row.items()} for row in csv.DictReader(stream)]


def verify_files(folder, names, meta):
    require(set(meta["files"]) == set(names), "unexpected file set")
    for name, sha in meta["files"].items():
        require(lab.digest(folder / name) == sha, name)


def positions(n):
    first = {1:0, 3:1, 12:4}.get(n, 0)
    return {(i % 4, i // 4) for i in range(first, first + max(0,n))}


def check_event(e, work, tick, target, r):
    require((e["tick"],e["target"]) == (tick,target), e)
    require(e["dimensions"] == 3 and e["submitted"] == e["serialized"] == len(work), e)
    require({(w["x"],w["z"]) for w in work} == positions(target) and len(work)==max(target,0), work)
    if target >= 0:
        require(0 <= e["blocked"] <= e["dirty"] <= 16 and e["dirty"]-e["blocked"] == target, e)
    if tick == 20000:
        require(e["fixture_wait"] >= e["remaining_ms"] * 1_000_000, e)
    else:
        require(e["fixture_wait"] == e["remaining_ms"] == e["cooling_before"] == 0, e)
    require(all(e[k] >= 0 for k in STAGES) and e["save"] >= e["levels"]+e["players"]+e["metadata"]
            and e["levels"] >= e["maps"] >= e["serialize"]
            and e["metadata"] >= e["file"] >= e["compress"]+e["replace"], e)
    require(0 <= e["return_gap"] <= r["wall"]-r["logic"]-e["save"]-e["prepare"], e)
    end = e["save"] + e["return_gap"]
    timeline = []
    for w in work:
        require(0 <= w["request"] <= w["submitted"] <= e["save"], w)
        require(w["request"] <= w["worker_start"] <= w["worker_end"] <= w["complete"], w)
        require(w["submitted"] <= w["complete"] and w["complete_by_tick"] >= tick, w)
        require((w["complete_by_tick"] == tick) == (w["complete"] <= end), w)
        timeline.extend([(w["request"],1), (w["complete"],-1)])
    peak = pending = 0
    for _, change in sorted(timeline):
        pending += change
        peak = max(peak, pending)
    return [
        sum(w["submitted"]-w["request"] for w in work),
        max((w["worker_start"]-w["request"] for w in work), default=0),
        sum(w["worker_end"]-w["worker_start"] for w in work),
        max((w["complete"] for w in work), default=0),
        sum(w["complete"] > e["save"] for w in work),
        sum(w["complete"] > end for w in work), peak,
        max((w["complete_by_tick"] for w in work), default=tick)]


def ticks(folder, f, ref):
    raw = gzip.decompress((folder / f"server{f}.csv.gz").read_bytes())
    lab.validate(raw, f, ref)
    rows = {}
    for r in csv.DictReader(io.StringIO(raw.decode())):
        t = int(r["server_tick"])
        data = tuple(int(r[k]) for k in FIELDS)
        require(r["event"] == "1" and min(data) >= 0 and data[-2:] == (0,0), r)
        rows[t] = data
    require(min(rows) == 60 and len(rows) == 59640, "replay length")
    return rows


def validate_counterexample(path):
    info = json.loads((path / "counterexample.json").read_text())
    require(info["sources"] == saves.sources() and info["flags"] == [*lab.FLAGS, "-Dchronon.noWait=true"], info)
    verify_files(path, ["server0.csv.gz","events0.csv","writes0.csv"], info)
    ticks(path, 0, lab.reference(gzip.decompress(layout.REF.read_bytes())))
    cases = read(path / "events0.csv")
    require("missing BlockPos{x=2, y=-59, z=5}" in info["failure"], info["failure"])
    require([r["tick"] for r in cases] == list(TICKS), cases)
    require(not read(path / "writes0.csv") and all(r["submitted"] == 0 for r in cases), cases)
    require([(r["dirty"],r["blocked"]) for r in cases[2:]] == [(1,1),(4,4),(16,16),(16,16)], cases)
    print("No-wait failure reproduced and archived")


def file_summary(path, out, meta, matched):
    data = json.loads((path / "manifest.json").read_text())
    require(data["sources"] == (save_sync.sources() if matched else save_files.sources()) and data["flags"] == lab.FLAGS
            and data["java"] == meta["java"], "file environment")
    verify_files(path, [f"files{f}.csv" for f in range(3)], data)
    result, pairs = [], []
    for f in range(3):
        rows = read(path / f"files{f}.csv")
        require(len(rows) == 220 and len({r["bytes"] for r in rows}) == 1, "file size")
        for i, r in enumerate(rows):
            require((r["pair"],r["position"]) == (i//2-10, i%2) and
                    r["prepared"] == (r["pair"]+r["position"]+f)%2, r)
            r["total"] = r["create"] + r["write"] + r["replace"]
        for k in ("write", "total"):
            diff = []
            for i in range(20,220,2):
                a,b = sorted(rows[i:i+2], key=lambda r:r["prepared"])
                diff.append(b[k]-a[k])
            pairs.append([f,k,len(diff),median(diff),sum(t<0 for t in diff)])
        for mode in (0,1):
            series = [r for r in rows if r["pair"] >= 0 and r["prepared"]==mode]
            for k in ("create","write","replace","total","cpu","alloc"):
                values = sorted(r[k] for r in series)
                result.append([f,mode,k,len(values),round(sum(values)/len(values),2),
                               *(values[i] for i in (49,94,98,99))])
    prefix = "sync-" if matched else ""
    write(out,prefix+"files.csv",["fork","prepared","metric","samples","mean","p50","p95","p99","max"],result)
    write(out,prefix+"pairs.csv",["fork","metric","samples","median_prepared_minus_live","prepared_faster"],pairs)


def report(folder, out, counterexample, files, sync):
    meta = json.loads((folder / "manifest.json").read_text())
    old = json.loads((PREVIOUS / "manifest.json").read_text())
    require(meta["sources"] == saves.sources() and meta["flags"] == lab.FLAGS
            and meta["properties"] == lab.PROPS and meta["order"] == saves.FORKS
            and meta["java"] == old["java"], "measurement provenance")
    names = [template.format(f) for f in saves.FORKS for template in
             ("server{}.csv.gz", "events{}.csv", "writes{}.csv")]
    verify_files(folder, names, meta)
    verify_files(PREVIOUS, [f"server{f}.csv.gz" for f in saves.FORKS], old)
    ref = lab.reference(gzip.decompress(layout.REF.read_bytes()))
    windows, events, controls = [], [], []
    pooled = defaultdict(list)
    for f in range(6):
        current = ticks(folder, f, ref)
        baseline = ticks(PREVIOUS, f, ref)
        for label, data in (("experiment14",baseline), ("experiment15",current)):
            for name, indices in (("pre",range(600,6000)),("natural",[6000]),("post",range(6001,11999))):
                controls.append([f,label,name,*stats([data[t] for t in indices])])
        snapshots = read(folder / f"events{f}.csv")
        writes = read(folder / f"writes{f}.csv")
        check = meta["checks"][str(f)]
        require(len(snapshots)==6 and len(writes)==16 and check["checked_barrels"]==36
                and check["reload_game_time"] == snapshots[-1]["game_time"], check)
        require(len({e["game_time"] - e["tick"] for e in snapshots}) == 1, "time drift")
        for i, (e,t,n) in enumerate(zip(snapshots,TICKS,(-1,0,*ORDER[f],0),strict=True)):
            case = ("natural","early",str(n),str(n),str(n),"late")[i]
            r = dict(zip(FIELDS,current[t],strict=True))
            io_data = check_event(e,[w for w in writes if w["tick"]==t],t,n,r)
            events.append({"fork":f,"case":case,**e,**{k:r[k] for k in EXTRA},**dict(zip(IO,io_data,strict=True))})
            for label, indices in (("before",range(t-100,t)), ("tick",[t]), ("after",range(t+1,t+101))):
                segment = [current[x] for x in indices]
                windows.append([f,case,t,label,*stats(segment)])
                pooled[case,label].extend(segment)
        windows.append([f,"all",0,"all",*stats(list(current.values()))])
    if counterexample:
        validate_counterexample(counterexample)
    out.mkdir(parents=True,exist_ok=True)
    if files:
        file_summary(files, out, meta, False)
    if sync:
        file_summary(sync, out, meta, True)
    write(out,"events.csv",events[0].keys(),[d.values() for d in events])
    write(out,"windows.csv",["fork","case","tick","window",*METRICS],windows)
    write(out,"controls.csv",["fork","experiment","window",*METRICS],controls)
    write(out,"summary.csv",["case","window",*METRICS],
          [[*k,*stats(v)] for k,v in pooled.items()])
    template = Path(__file__).with_name("save_view.html").read_text(encoding="utf8")
    (out/"saves.html").write_text(template.replace("__EVENTS__",json.dumps(events,separators=(",",":"))),
                                  encoding="utf8",newline="\n")
    print("Verified 357840 ticks, six reloads and", sum(e["submitted"] for e in events),"chunk writes")
    for case in ("natural","early","1","3","12","late"):
        group = [e for e in events if e["case"]==case]
        print(case, "medians in ms", {k:round(median(e[k] for e in group)/1e6,3)
              for k in ("wall","prepare","save","levels","serialize","metadata","file","compress","replace","last_complete")})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    parser.add_argument("--counterexample",type=Path)
    parser.add_argument("--files",type=Path)
    parser.add_argument("--sync",type=Path)
    parser.add_argument("--output",type=Path)
    args = parser.parse_args()
    report(args.folder,args.output or args.folder.parent,args.counterexample,args.files,args.sync)
