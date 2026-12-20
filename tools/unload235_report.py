"""Small-step queue counterexamples. No server or JVM is needed."""
import argparse
from collections import defaultdict
from itertools import permutations
import csv
import gzip
import hashlib
import json
from pathlib import Path
from queue235 import MODES,Queue,ActiveQueue


ROOT=Path(__file__).resolve().parents[1]


def orbit(n):
    # One explicitly acquired post-drop reference per departure. A return
    # cancels the pending removal, not the already enqueued callback.
    script=["p4"]
    places="ABCDEFGH"[:n]
    active=set()
    for i in range(32):
        h=places[i%n]
        if h in active: script.extend(("r"+h,"-"+h))
        script.extend(("d"+h,"+"+h,"p12"))
        active.add(h)
    script+=["p128",*["-"+h for h in places],"p64"]
    return " ".join(script)


# Script, one-shot in-callback interventions, content overrides.
CASES={
    "idle":("p8",{},{}),
    "blockedBeforeDrop":("+A dA -A dA p2",{},{}),
    "one":("dA +A p32 -A p2",{},{}),
    "arrive":("wC dA dC +A p1 sC1 -A p2",{},{}),
    "even":("dA dB +A +B p2 -A -B p2",{},{}),
    "odd":("dA dB +A +B p3 -A -B p2",{},{}),
    "armRace":("dA +A p2",{"beforeArmA":"-A"},{}),
    "reentrant":("wC dA dB dC +A p4",{"afterRemoveB":"sC1 -A"},{}),
    "reacquire":("dA +A p1 -A +A p1 -A p1",{},{}),
    "changedFuture":("dA wA p1 sA1 p1",{},{}),
    "newerPending":("wA dA wA sA1 p1 sA2 p1",{},{}),
    "olderLate":("wA dA wA sA2 p1 sA1 p1",{},{}),
    "refsFirst":("dA +A wA p1 -A p1 sA1 p1",{},{}),
    "futureFirst":("dA +A wA p1 sA1 p2 -A p1",{},{}),
    "cancelBeforePoll":("dA wA xA1 p1",{},{}),
    "cancelAfterPoll":("dA wA p1 xA1 p1",{},{}),
    "failBeforePoll":("dA wA eA1 p1",{},{}),
    "failAfterPoll":("dA wA p1 eA1 p1",{},{}),
    "failWhileParked":("dA +A p1 wA eA1 -A p1",{},{}),
    "back":("dA +A p2 rA -A p1",{},{}),
    "sameIdentity":("dA rA dB dA p4",{},{}),
    "newIdentity":("dA rA da p2",{},{}),
    "otherDimension":("dA dX p2",{},{}),
    "noContent":("dA dB dC p3",{},{"A":"null","B":"proto"}),
    "depart":("p8 dA +A p96 -A p1",{},{}),
    "readyAtTail":("dA dB dC dD dE dF dG dH +A +B +C +D +E +F +G p64 -A -B -C -D -E -F -G p12",{},{}),
    "two":(orbit(2),{},{}),
    "eight":(orbit(8),{},{}),
    "unresolved":("dA +A p1024",{},{}),
}


def enumerate_scripts():
    # Independent actions between explicit poll opportunities. Every prefix
    # starts with a valid initial drop. No dropping while already referenced.
    sets=[
        ("dA +A","-A p1 p1"),
        ("dA wA","sA1 p1 p1"),
        ("dA +A wA","-A sA1 p1 p1"),
        ("dA +A wA","-A xA1 p1 p1"),
        ("dA +A wA","-A eA1 p1 p1"),
        ("wA dA wA","sA1 sA2 p1 p1"),
        ("wC dA dC +A","-A sC1 p1 p1"),
        ("dA dB +A +B","-A -B p1 p1 p1 p1"),
        ("dA rA","da dB p1 p1"),
        ("dA rA","dA dB p1 p1"),
        ("dA +A p1 -A","p1 +A -A"),
    ]
    scripts=set()
    for prefix,actions in sets:
        for p in permutations(actions.split()):
            if "+A" in p and p.index("-A")<p.index("+A"): continue
            scripts.add(" ".join([prefix,*p,"p8"]))
    return sorted(scripts,key=lambda s:(len(s.split()),s))


def run(mode,case,trace=False):
    script,hooks,kinds=case
    q=Queue(mode,trace)
    q.hooks=dict(hooks)
    for h,kind in kinds.items(): q.people[h].kind=kind
    q.run(script)
    if q.hooks: raise ValueError("unused hook")
    return q


def result(name,mode,q,ref):
    ready,wait_zero,wait_edge,wait_future=q.outstanding()
    return dict(case=name,mode=mode,checks=q.polls,failed=q.failures,proof_reads=q.proof_reads,
                elided=q.elided,subscriptions=q.registrations,stopped=int(q.stopped),ready=ready,wait_zero=wait_zero,
                wait_edge=wait_edge,wait_future=wait_future,pending=len(q.pending),
                removed=q.removed,save_calls=sum(e[1]=="saveCall" for e in q.effects),
                level_unloads=sum(e[1]=="levelUnload" for e in q.effects),
                completion_errors=sum(e[1]=="completion" for e in q.effects),
                order=" ".join(q.order()),same_order=int(q.order()==ref.order()),
                same_effects=int(q.state()==ref.state()))


def sweep():
    scripts=enumerate_scripts()
    for mode in MODES:
        bad=time_only=wrong_order=0
        first=None
        for script in scripts:
            ref=Queue().run(script)
            q=Queue(mode).run(script)
            if q.state()!=ref.state():
                bad+=1
                if first is None: first=script
                if [e[1:] for e in q.effects]==[e[1:] for e in ref.effects] and q.pending==ref.pending:
                    time_only+=1
            if q.order()!=ref.order(): wrong_order+=1
        yield dict(mode=mode,n=len(scripts),mismatches=bad,time_only=time_only,
                   removal_sequence_mismatch=wrong_order,first=first or "")


def budget():
    # One reactivated holder, its future already succeeded. Budget is synthetic.
    for mode,cost in (("host",4),("reuse",1),("notify",4),("closed",4)):
        q=ActiveQueue(mode)
        q.phase("A",0)
        q.run("rA +A")
        for frame in range(1,5):
            if frame==4: q.run("-A")
            start=q.polls,q.elided
            q.phase("A" if frame==4 else "",64//cost)
            polls,elided=q.polls-start[0],q.elided-start[1]
            # Fold preserves the logical queue rotation and budget, not physical time.
            yield dict(mode=mode,frame=frame,units_per_poll=cost,checks=polls,folded=elided,
                       save_budget=int((polls+elided)*cost<64),removed=q.removed,
                       pending=len(q.pending),queued=len(q.queue))


def wall():
    # Same fixed moment of release, different number of completed failures.
    for mode,cost in (("host",4),("reuse",1),("notify",4),("closed",4)):
        q=ActiveQueue(mode)
        q.phase("AB",0)
        q.run("rA rB +A +B")
        q.phase("",12//cost)
        checks=q.polls
        q.run("-A -B")
        q.phase("AB",4)
        yield dict(mode=mode,cost=cost,deadline=12,checks=checks,elided=q.elided,
                   order=" ".join(q.order()))


def backlog():
    # aqb.b snapshots max(0, queue.size()-2000) before its poll loop.
    # Even a consistently closed budget cannot stop these mandatory polls.
    arrivals="B"+"".join(chr(0x4e00+i) for i in range(1999))
    for mode in ("host","notify","cancelOld","prefix"):
        q=ActiveQueue(mode)
        for frame,drops in enumerate(["A",*[arrivals[i:i+200] for i in range(0,2000,200)],""]):
            if frame==1: q.run("rA +A")
            before,minimum=q.phase(drops,0)
            yield dict(mode=mode,frame=frame,drops=len(drops),allowed=0,before=before,minimum=minimum,
                       after=len(q.queue),parked=q.outstanding()[1],removed=q.removed,
                       pending=len(q.pending),refs_A=q.people["A"].refs,first=q.order()[0] if q.removed else "")


def phase_order(mode,initial="AB",n=3,release="AB",again="AB",trace=False):
    q=ActiveQueue(mode,trace)
    q.phase(initial,0)
    q.run("rA rB +A +B")
    q.phase("",n)
    q.run(" ".join("-"+h for h in release))
    q.phase(again,4)
    return q


def interpose(mode,trace=False):
    q=ActiveQueue(mode,trace)
    q.run("wB")
    q.phase("AB",0)
    q.run("rA +A")
    q.phase("",1)
    q.run("sB1 -A")
    q.phase("A",3)
    return q


def duplicate(mode,trace=False):
    q=ActiveQueue(mode,trace)
    q.phase("AB",0)
    q.run("rA")
    q.phase("A",0)
    q.run("rA rB +A +B")
    q.phase("",3)
    q.run("-A -B")
    q.phase("AB",5)
    return q


def constrained(tables,traces):
    for mode in MODES:
        changed=shifted=0
        for initial in ("AB","BA"):
            for release in ("AB","BA"):
                for again in ("AB","BA"):
                    for n in range(1,9):
                        args=initial,n,release,again
                        ref=phase_order("host",*args)
                        q=phase_order(mode,*args)
                        changed+=q.order()!=ref.order()
                        shifted+=q.state()!=ref.state()
        tables["constrained"].append(dict(mode=mode,n=64,order=changed,effects=shifted))
    for name,make in (("activeEven",lambda m:phase_order(m,n=2,trace=True)),
                      ("activeOdd",lambda m:phase_order(m,trace=True)),
                      ("activeInsert",lambda m:interpose(m,True)),
                      ("activeDuplicate",lambda m:duplicate(m,True))):
        traces[name]={"trials":{}}
        ref=make("host")
        for mode in MODES:
            q=make(mode)
            tables["active"].append(result(name,mode,q,ref))
            if mode in ("host","notify","generation","cancelOld","rank","merge","prefix"):
                traces[name]["trials"][mode]=q.trace


def audit_contract():
    for name,(script,hooks,kinds) in CASES.items():
        q=ActiveQueue()
        q.hooks=dict(hooks)
        for h,kind in kinds.items(): q.people[h].kind=kind
        try:
            q.run(script)
            issue=""
        except ValueError as e:
            issue=str(e)
        yield dict(case=name,active_only=int(not issue),first=issue)


def windows():
    for name in ("two","eight"):
        script=CASES[name][0]
        for mode in ("host","notify","closed","prefix"):
            q=Queue(mode)
            window=0
            for token in script.split():
                q.run(token)
                if token.startswith("p"):
                    ready,parked,edge,future=q.outstanding()
                    yield dict(case=name,mode=mode,window=window,clock=q.t,pending=len(q.pending),
                               acquired=sum(v.refs for v in q.people.values()),queued=ready,
                               parked=parked+edge,subscribed=future,polls=q.polls,elided=q.elided,
                               proof_reads=q.proof_reads,removed=q.removed)
                    window+=1


def previous():
    root=ROOT/"experiments/234/runs"
    manifest=json.loads((root/"manifest.json").read_text(encoding="utf8"))["files"]
    for job in ("0HM","0RM","1RM"):
        file=job+"-retry234.csv.gz"
        raw=(root/file).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=manifest[file]: raise ValueError("prior digest")
        data=list(csv.DictReader(gzip.decompress(raw).decode("ascii").splitlines()))
        if len(data)!=896: raise ValueError("prior length")
        for stage,start in (("pressure",640),("stop",768)):
            rows=data[start:start+128]
            fails=sum(int(r["generation"]) for r in rows)
            if any(int(r["sync"]) for r in rows): raise ValueError("new dependency")
            counts=[int(r["distinct"]) for r in rows]
            yield dict(job=job,stage=stage,n=len(rows),failures=fails,
                       min_distinct=min(counts),max_distinct=max(counts),repeat=fails-sum(counts),
                       armed_pending=sum(int(r["waiting"]) for r in rows),
                       removed=sum(int(r["removed"]) for r in rows))


def report(root,out):
    if root.resolve()!=(ROOT/"experiments/235").resolve(): raise ValueError("expected experiment 235")
    tables=defaultdict(list)
    traces={}
    for name,case in CASES.items():
        ref=run("host",case)
        if ref.stopped: raise ValueError("invalid reference script "+name)
        keep=name not in ("two","eight","unresolved")
        if keep: traces[name]=dict(script=case[0],hooks=case[1],content=case[2],trials={})
        for mode in MODES:
            q=run(mode,case,keep)
            tables["cases"].append(result(name,mode,q,ref))
            if keep and (mode in ("host","notify","closed") or q.state()!=ref.state()):
                traces[name]["trials"][mode]=q.trace
    tables["sweep"].extend(sweep())
    tables["budget"].extend(budget())
    tables["wall"].extend(wall())
    tables["backlog"].extend(backlog())
    tables["contract"].extend(audit_contract())
    constrained(tables,traces)
    tables["windows"].extend(windows())
    tables["prior"].extend(previous())
    out.mkdir(parents=True,exist_ok=True)
    for name,rows in tables.items():
        with (out/(name+".csv")).open("w",encoding="utf8",newline="") as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    (out/"witness.json").write_text(json.dumps(traces,indent=1)+"\n",encoding="utf8",newline="\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    p.add_argument("--output",required=True,type=Path)
    a=p.parse_args()
    report(a.root,a.output)
