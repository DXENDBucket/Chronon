"""Verify the original Demo 5 behavior and the exact cuts used for incremental recovery."""
from qa_pointer import sources_match
import json
import industrial188_report as host
import restore191_runs as d
from cross61_report import check,cli,write


def analyze(raw):
    check(sources_match(raw["sources"],d.sources()),"vault provenance")
    check(all(raw[k] is True for k in ("refused_missing","booted_play","verified_earlier")),"restore proof")
    stages=raw["stages"]
    check([r["stage"] for r in stages]==["seed","play","resume"],"stage order")
    check([r["player"] for r in stages]==[0,1,1],"player save")
    total=0
    for i,s in enumerate(stages):
        check(min(s[k] for k in ("logical_B","pack_B","manifest_B","files"))>0,"size")
        inherited=s["inherited_B"]
        check(inherited>=0 and (inherited>0)==bool(i) and s["logical_B"]>=s["pack_B"]+inherited,"prior payload")
        added=s["pack_B"]+s["manifest_B"]+64*(i==0)
        total+=added
        yield dict(**s,new_B=added,total_B=total)


def report(root,out):
    host.report(root,out)
    raw=json.loads((root/"runs/manifest.json").read_bytes())
    write(dict(backup=list(analyze(raw["vault"]))),out)


if __name__=="__main__":
    cli(report)
