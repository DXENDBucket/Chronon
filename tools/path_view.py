"""Build the self-contained critical-path explorer from verified station tables."""
from pathlib import Path
import json
from revision290_report import rows,check
from argparse import ArgumentParser

ROOT=Path(__file__).resolve().parents[1]
DEST=ROOT/"docs/critical-path.html"
TEMPLATE=Path(__file__).with_suffix(".html.in")


def render(data):
    def table(n,k):return rows(data/str(n)/(k+".csv"))
    records=[]
    write=table(302,"prior")
    for r in table(302,"blocking"):
        x=r["site"]
        cost=sum(int(v["other_region"]) for v in write if v["kind"]=="5" and v["site"]==x)
        held=int(r["prior"])+int(r["direct"])
        sync=int(r["get_ns"])
        check(0<=cost<=held<=sync,"partition")
        records.append([int(x),sync,cost,held-cost,sync-held,int(r["prior"])])
    check(len(records)==7 and sum(r[2] for r in records)==2317905300,"cross-region trace")
    records.sort(key=lambda r:r[0])
    first={}
    for r in table(304,"first"):
        key=r["job"][0]
        if key in "67":continue
        row=[int(r[k]) for k in "x cycle tick sync service_gap full post publication send applied needed stand entry use".split()]
        first.setdefault(key,[]).append(row)
    check(set(first)==set("01234589") and all(len(f)==14 for f in first.values()),"worlds")
    for f in first.values():
        f.sort(key=lambda r:(r[1],r[0]))
        check([r[0] for r in f]==[r[0] for r in records]*2,"order")
    table_data=json.dumps([records,first],separators=(",",":"))
    return TEMPLATE.read_text(encoding="utf8").replace("__EVIDENCE__",table_data)


if __name__=="__main__":
    p=ArgumentParser(description=__doc__)
    p.add_argument("--check",action="store_true")
    args=p.parse_args()
    text=render(ROOT/"experiments").encode("utf8")
    if args.check:check(DEST.read_bytes()==text,"outdated graphic")
    else:DEST.write_bytes(text)
    print(DEST.name,len(text),"bytes")
