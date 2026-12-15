"""Validate paired input and semantic traces, then summarize measured ticks."""
import csv, gzip, json, math, statistics, sys
from collections import defaultdict
from pathlib import Path

def write(path, records):
    with path.open("w", newline="",encoding="utf8") as f:
        w = csv.DictWriter(f,fieldnames=records[0])
        w.writeheader()
        for row in records:
            w.writerow({k:round(v,5) if isinstance(v,float) else v for k,v in row.items()})

def load(directory):
    plan = list(csv.reader((directory/"plan.csv").read_text().splitlines()))
    expected = {}
    for name,n,q,d,r,w,k in plan:
        for i in [-int(w), *range(int(k))]:
            expected[name,i] = tuple(map(int,(n,q,d,r,w,k)))
    reference = {}
    runs = {}
    orders = json.loads((directory/"environment.json").read_text())["orders"]
    for pair,order in enumerate(orders.split(),1):
        for mode in order.split(","):
            groups = defaultdict(list)
            file = directory/f"{pair}-{mode}.csv.gz"
            with gzip.open(file,"rt") as f:
                seen = set()
                for row in csv.DictReader(f):
                    name = row.pop("phase")
                    a = {k:int(v) for k,v in row.items()}
                    key = name,a["t"]
                    if key in seen or expected[key] != tuple(a[k] for k in ("n","q","dense","permille","warmup","samples")):
                        raise ValueError((file,key,"unexpected tick or plan"))
                    seen.add(key)
                    trace = tuple(a[k] for k in ("moved","crossed","tested","returned","hash","reused"))
                    if trace != reference.setdefault(key,trace):
                        raise ValueError((file,key,"first divergent trace",trace,reference[key]))
                    if mode=="observe" and a["t"]>=0:
                        if (a["calls"]!=a["n"]+a["q"] or a["callbacks"]!=a["moved"]
                            or a["adds"]!=a["crossed"] or a["hits"]!=a["returned"]):
                            raise ValueError((file,key,"unexpected host activity",a))
                    groups[name,a["t"]<0].append(a)
            if seen!=expected.keys():
                raise ValueError((file,"missing ticks",len(expected)-len(seen)))
            runs[pair,mode] = groups
    print(f"{directory}: {len(runs)} runs, {len(reference)} rows each, matching order and result fingerprints")
    return runs

def summarize(name, mode, pair, rows):
    def avg(k):
        return statistics.fmean(r[k] for r in rows)
    def pct(x):
        return ordered[math.ceil(len(rows)*x)-1]/1000
    ordered = sorted(r["wall_ns"] for r in rows)
    def ratio(a,b):
        return 100*avg(a)/avg(b) if avg(b) else 0
    # Reconstruct minimum accumulated service debt at 20 TPS, independent
    # of any server catch-up reset. Not the server executor queue.
    debt = peak = 0
    for r in rows:
        debt = max(0, debt + r["wall_ns"] - 50_000_000)
        peak = max(peak,debt)
    windows = [statistics.fmean(r["wall_ns"] for r in rows[i:i+20]) / 1e6
               for i in range(0,len(rows)-19,20)]
    data = dict(phase=name,mode=mode,pair=pair,ticks=len(rows),
                mean_us=avg("wall_ns")/1000,p50_us=pct(.5),p95_us=pct(.95),p99_us=pct(.99),
                max_us=max(ordered)/1000,over50_pct=100*sum(t>50_000_000 for t in ordered)/len(rows),
                cpu_us=avg("cpu_ns")/1000,alloc_B=avg("alloc_B"),peak_heap_MiB=max(r["heap_B"] for r in rows)/2**20,
                max_queue=max(max(r["queue_in"],r["queue_out"]) for r in rows),done=sum(r["done"] for r in rows),
                move_pct=ratio("moved","n"),cross_pct=ratio("crossed","n"),cross_of_movers_pct=ratio("crossed","moved"),
                reuse_pct=ratio("reused","q"),matches_per_query=ratio("tested","q")/100,
                accepted_per_query=ratio("returned","q")/100,
                move_us=avg("move_batch_ns")/1000,query_us=avg("query_batch_ns")/1000,
                setup_us=avg("setup_ns")/1000,setup_B=avg("setup_B"))
    if mode=="observe":
        data.update({k:avg(k) for k in ("calls","candidates","intersections","hits","adds","callbacks")})
        data.update(level_us=avg("level_ns")/1000,callback_us=avg("callback_ns")/1000)
    if pair!="all":
        data.update(end_debt_ms=debt/1e6,peak_debt_ms=peak/1e6,
                    windows_ms=" ".join(f"{v:.3f}" for v in windows))
    return data

def analyze(directory):
    runs = load(directory)
    individual, pooled, cold, deltas = [], [], [], []
    merged = defaultdict(list)
    by_key = {}
    for (pair,mode),groups in runs.items():
        for (name,first),rows in groups.items():
            s = summarize(name,mode,pair,rows)
            if first:
                cold.append(s)
            else:
                individual.append(s)
                merged[name,mode].extend(rows)
                by_key[pair,mode,name] = s
    for (name,mode),rows in merged.items():
        pooled.append(summarize(name,mode,"all",rows))
    for (pair,mode,name),s in by_key.items():
        if mode=="java": continue
        b = by_key[pair,"java",name]
        d = dict(phase=name,mode=mode,pair=pair)
        for k in ("mean_us","p50_us","p95_us","p99_us","move_us","query_us","alloc_B"):
            d[k+"_delta"] = s[k]-b[k]
            if k in ("mean_us","p95_us","p99_us"):
                d[k+"_pct"] = 100*(s[k]/b[k]-1)
        deltas.append(d)
    for file,data in (("runs",individual),("summary",pooled),("first",cold),("paired",deltas)):
        if data:
            # Observation-only fields stay empty for the other modes.
            data.sort(key=lambda r:r["mode"]!="observe")
            write(directory/(file+".csv"),data)

if __name__=="__main__":
    for path in sys.argv[1:]:
        analyze(Path(path))
