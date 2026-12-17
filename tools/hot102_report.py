"""Find the first stale certificate in a bounded model. Preserve all input/output rows."""
import hot102_runs as d
from off92_report import write,cli,check

RULES=("hit","writes","exposure")


def report(root,out):
    cases=list(d.domain())
    allrows=[d.replay(case,rule) for rule in RULES for case in cases]
    summary=[]
    first=[]
    for rule in RULES:
        for action in d.ACTIONS:
            rows=[r for r in allrows if r["action"]==action and r["rule"]==rule]
            bad=[r for r in rows if r["wrong"]]
            if bad:
                first.append(bad[0])
            summary.append(dict(rule=rule,action=action,cases=len(rows),
                bulk=sum(r["bulk"] for r in rows),wrong=len(bad),
                callback_wrong=sum(r["owner"]<r["n"] for r in bad)))
    check(not any(r["wrong"] for r in allrows if r["rule"]=="exposure"),"unsafe admission")
    write(dict(summary=summary,first=first,traces=allrows),out)


if __name__=="__main__":
    cli(report)
