"""Generate an offline chart. All values come from the analyzer CSVs."""
import csv, json, sys
from pathlib import Path

def read(folder):
    def csv_rows(name):
        return list(csv.DictReader((folder/(name+".csv")).open(encoding="utf8")))
    phases = {}
    for name,n,q,d,rate,warm,count in csv.reader((folder/"plan.csv").read_text().splitlines()):
        if int(count):
            phases[name] = dict(n=n,q=q,dense=int(d),rate=int(rate)/10,runs={})
    for row in csv_rows("summary")+csv_rows("runs"):
        phases[row["phase"]]["runs"][row["mode"]+row["pair"]] = {
            k:float(v) for k,v in row.items() if k in
            "mean_us p50_us p95_us p99_us over50_pct alloc_B move_us query_us reuse_pct move_pct cross_pct ticks".split()}
    return phases

if __name__=="__main__":
    root=Path(sys.argv[1])
    data={k:read(root/k) for k in ("latency","capacity")}
    template=Path(__file__).with_name("chart.html").read_text(encoding="utf8")
    (root/"index.html").write_text(template.replace("/*DATA*/",json.dumps(data,separators=(",",":"))),encoding="utf8")
