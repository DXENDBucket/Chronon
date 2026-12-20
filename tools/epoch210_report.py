"""Rebuild report tables for #210. Replay the #203 archives, never live worlds."""
from collections import defaultdict
from copy import deepcopy
from qa_history import report_matches
import csv
import json

from cross61_report import cli,write
import epoch210 as e
import epoch210_runs as d
from epoch210_owner import Owner

check=e.require


def rejected(operation,why):
    try:
        operation()
    except e.Refused as exc:
        check(str(exc)==why,"unexpected refusal: "+str(exc))
        return
    raise AssertionError("accepted: "+why)


def process(root):
    source=root/"runs"
    meta=json.loads((source/"manifest.json").read_bytes())
    check(report_matches(meta["sources"],d.fingerprint(),"tools/epoch203_report.py") and
          meta["process"]==e.digest((source/"process.csv").read_bytes()).hex(),
          "inputs changed")
    with (source/"process.csv").open(encoding="ascii",newline="") as f:
        return list(csv.DictReader(f))


def process_rows(rows,mode,stage,plan):
    records=[r for r in rows if r["mode"]==mode and r["stage"]==stage]
    check([r["interrupted_after"] for r in records]==d.actions(plan),"missing process")
    for r in records:
        after=r["interrupted_after"] in ("published","reply")
        reply=r["interrupted_after"]=="reply"
        check(int(r["exit"])==(0 if reply else d.EXIT) and int(r["reply"])==reply and
              r["recovered"]==(stage if after else d.TRUSTED[d.TRUSTED.index(stage)-1]) and
              r["retry"]==("already" if after else "committed") and r["final"]==stage,"process evidence")
    return dict(stage=stage,processes=len(records),old=len(records)-2,new=2,
                lost_reply=1,applied_once=len(records))


def truncate(db,receipt):
    """Every proper byte prefix of every reachable page, index, root and receipt."""
    stream=receipt.stream
    n,index=e.header(db,receipt)
    check(n==3,"fixture")
    ids=[receipt.root,index,*e.children(e.load(db,index),n,1)]
    cases=0
    for key in ids:
        old=db.objects.pop(key)
        rejected(lambda:e.recover(db,stream),"missing page")
        for i in range(len(old)):
            db.objects[key]=old[:i]
            rejected(lambda:e.recover(db,stream),"substituted page")
            cases+=1
        db.objects[key]=old
    raw=db.token()
    for i in range(len(raw)):
        db.witness=raw[:i]
        rejected(lambda:e.recover(db,stream),"missing or torn witness")
    db.witness=raw
    check(e.recover(db,stream)[0]==receipt,"post-fault")
    return dict(referenced_objects=len(ids),missing_rejected=len(ids),prefixes_rejected=cases,
                receipt_prefixes_rejected=len(raw))


def capture(mode,archive,tables,images):
    """Distinguish old labels that encode the same bytes from stale, balanced wrong states."""
    names=d.TRUSTED[:4]
    columns=("ledger","physical","player")
    owner=Owner(archive["raw"])
    cuts={}
    old=None
    for stage in names:
        if old:
            for i,value in d.changes(old,archive[stage]):
                owner.replace(i,value)
        cuts[stage]=owner.freeze()
        old=archive[stage]
    for row in tables["mix"]:
        origin=[row[k] for k in columns]
        now=max(origin,key=names.index)
        expected=archive[now]
        supplied=tuple(archive[stage][i] for i,stage in enumerate(origin))
        same=supplied==expected
        # After pinning: replace only the page body. A valid receipt must never return wrong bytes.
        db=deepcopy(images[now])
        receipt=e.Receipt.parse(db.token())
        _,tree=e.header(db,receipt)
        for key,data in zip(e.children(e.load(db,tree),3,1),supplied):
            db.objects[key]=b"P"+data
        if same:
            check(e.recover(db,d.stream(mode))[1]==expected,"same bytes")
        else:
            rejected(lambda:e.recover(db,d.stream(mode)),"substituted page")
        # Before pinning: if the host hands over a mixed view with a fresh ID, all digests agree.
        previous=names.index(now)-1
        db=deepcopy(images[names[previous]]) if previous>=0 else e.Memory()
        old=archive[names[previous]] if previous>=0 else None
        before=e.Receipt.parse(db.token()) if previous>=0 else None
        plan=e.prepare(db,d.stream(mode),3,before,d.changes(old,supplied))
        e.commit(db,plan)
        check(e.recover(db,d.stream(mode))[1]==supplied,"wrong test")
        # Independent capture oracle. A lost update notification is tested separately.
        samples=tuple(cuts[stage].pages[i] for i,stage in enumerate(origin))
        if same:
            edits=cuts[now].pin(samples)
            check(edits==tuple(d.changes(old,expected)),"wrong owner updates")
        else:
            rejected(lambda:cuts[now].pin(samples),"wrong owner version")
        yield {k:row[k] for k in columns}|dict(target=now,mixed=1-row["same"],balanced=row["balanced"],
            byte_equal=int(same),post_pin_rejected=int(not same),
            pre_pin_bad_but_balanced=int(row["balanced"] and not same),owner_refused=int(not same))


def witnesses(mode,images,archive):
    """Identical surviving bytes after complete rollback cannot identify the missing generation."""
    old=images["barrel"]
    new=images["player"]
    sid=d.stream(mode)
    seen=e.Receipt.parse(new.token())
    first=e.Receipt.parse(old.token())
    incomplete=deepcopy(new)
    incomplete.witness=None
    rejected(lambda:e.recover(incomplete,sid),"missing or torn witness")
    truncated=deepcopy(new)
    for k in set(new.objects)-set(old.objects): del truncated.objects[k]
    rejected(lambda:e.recover(truncated,sid),"missing page")
    # Construct a valid uncommitted child; replacing only the witness rewinds the visible view.
    branch=deepcopy(new)
    branch.witness=old.witness
    check(e.recover(branch,sid)==(first,archive["barrel"]),"admission without witness")
    rejected(lambda:e.recover(branch,sid,seen),"wrong confirmed root")
    truncated.witness=old.witness
    check(vars(truncated)==vars(old) and e.recover(truncated,sid)==(first,archive["barrel"]),"rollback")
    rejected(lambda:e.recover(truncated,sid,seen),"wrong confirmed root")
    # Valid alternate same-number branch, e.g. a different holder or rejected input.
    fork=deepcopy(old)
    f=e.prepare(fork,sid,3,first,[])
    e.commit(fork,f)
    check(f.after.epoch==seen.epoch and f.after.root!=seen.root and
          e.recover(fork,sid)[1]==archive["barrel"],"same-number fork")
    rejected(lambda:e.recover(fork,sid,seen),"wrong confirmed root")
    # New checkpoint must not conceal damage to an inherited page.
    n,key=e.header(old,first)
    inherited=e.children(e.load(old,key),n,1)[0]
    variant=deepcopy(old)
    plan=e.prepare(variant,sid,3,first,d.changes(archive["barrel"],archive["player"]))
    del variant.objects[inherited]
    rejected(lambda:e.commit(variant,plan),"missing page")
    check(variant.token()==old.token(),"published partial history")
    for name,local,pinned in (
        ("missing_witness","refuse","refuse"),("tail_lost_witness_survived","refuse","refuse"),
        ("witness_rewound","barrel","refuse"),("witness_and_tail_rewound","barrel","refuse"),
        ("same_ordinal_fork","barrel","refuse"),("inherited_page_missing","refuse","refuse")):
        yield dict(fault=name,local_receipt=local,with_external_player_receipt=pinned)


def handoff(mode,archive):
    """Two synthetic contenders based on the barrel state. Neither is a second recorded player."""
    sid=d.stream(mode+"/two")
    db=e.Memory()
    empty=b"\0\0"
    initial=(*archive["barrel"],empty)
    p1=(*archive["player"],empty)
    p2=(*p1[:2],empty,p1[2])
    seed=e.prepare(db,sid,4,None,enumerate(initial))
    e.commit(db,seed)
    a=e.prepare(db,sid,4,seed.after,d.changes(initial,p1))
    b=e.prepare(db,sid,4,seed.after,d.changes(initial,p2))
    check(a.after.epoch==b.after.epoch and a.after.root!=b.after.root,"same count, different recipient")
    check(e.commit(db,a)=="committed" and e.commit(db,a)=="already","reply")
    rejected(lambda:e.commit(db,b),"stale base")
    check(e.recover(db,sid)==(a.after,p1),"concurrent winner")
    pinned=bytearray(empty)
    transfer=e.prepare(db,sid,4,a.after,[(2,pinned),(3,p1[2])])
    pinned[:]=p1[2]  # Mutation after pin must not introduce a second item.
    e.commit(db,transfer)
    rejected(lambda:e.commit(db,a),"stale base")
    check(e.recover(db,sid)==(transfer.after,p2),"handoff")
    return dict(initial_holder="barrel",claim="p1",duplicate="already",competing_claim="refused",
                transfer="p1-to-p2",stale_retry="refused",final_p1=p2[2][-1],final_p2=p2[3][-1])


def ownership(mode,archive):
    """Pin first, publish later. Compare an explicit unknown writer with two silent omissions."""
    sid=d.stream(mode)
    owner=Owner(archive["raw"])
    previous=None
    queue=[]
    for stage in d.TRUSTED:
        if previous:
            for i,v in d.changes(previous,archive[stage]): owner.replace(i,v)
        queue.append(owner.freeze())
        previous=archive[stage]
    # Even the very first write must still restore raw after the host has reached cold.
    db=e.Memory()
    before=prior=None
    for stage,cut in zip(d.TRUSTED,queue):
        plan=cut.plan(db,sid,before,prior)
        e.commit(db,plan)
        check(e.recover(db,sid,plan.after)[1]==archive[stage],"pinned pages drifted")
        before,prior=plan.after,cut
    for condition in ("all","declared_unknown","missed_container","missed_both"):
        owner=Owner(archive["barrel"])
        seed=owner.freeze()
        db=e.Memory()
        first=seed.plan(db,sid,None,None)
        e.commit(db,first)
        if condition=="declared_unknown":
            owner.unknown_access()
            rejected(owner.freeze,"untracked mutation possible")
            check(e.recover(db,sid,first.after)[1]==archive["barrel"],"invalidated path committed")
            yield dict(coverage=condition,outcome="stop",new_commit=0,player="-",barrel="-",surplus="-")
            continue
        for slot,value in d.changes(archive["barrel"],archive["player"]):
            if condition=="all" or (condition=="missed_container" and slot==2):
                owner.replace(slot,value)
        plan=owner.freeze().plan(db,sid,first.after,seed)
        e.commit(db,plan)
        _,actual=e.recover(db,sid,plan.after)
        player=actual[2][1]
        bucket=int(actual[1]==archive["barrel"][1])
        check((actual==archive["player"])==(condition=="all"),"hidden write")
        if condition=="missed_container":
            check((actual==archive["natural"])==(mode=="sprint"),"natural cut replay")
        yield dict(coverage=condition,outcome="correct" if actual==archive["player"] else "wrong",
                   new_commit=1,player=player,barrel=bucket,surplus=player+bucket-1)


class Meter(e.Memory):
    def __init__(self):
        super().__init__()
        self.read=0

    def get(self,key):
        data=super().get(key)
        self.read+=len(data) if data else 0
        return data


def scale(archive):
    """Synthetic static pages around the same #203 barrel -> player change. Byte accounting only."""
    for count in (16,256,4096,65536):
        for layout in ("adjacent","split"):
            slots=(0,1,2) if layout=="adjacent" else (0,count//2,count-1)
            mapping=dict(zip(slots,archive["barrel"]))
            initial=tuple(mapping.get(i,i.to_bytes(8,"big")+bytes(24)) for i in range(count))
            db=Meter()
            sid=d.stream(f"scale/{count}/{layout}")
            seed=e.prepare(db,sid,count,None,enumerate(initial))
            e.commit(db,seed)
            del seed
            before=e.Receipt.parse(db.token())
            edits=[(slots[i],new) for i,new in d.changes(archive["barrel"],archive["player"])]
            check(len(edits)==2,"scale fixture")
            db.read=0
            plan=e.prepare(db,sid,count,before,edits)
            check(db.read==plan.index_read,"prepare reads")
            db.read=0
            e.commit(db,plan)
            verify=db.read
            db.read=0
            pages=e.recover(db,sid,plan.after)[1]
            check(all(pages[i]==dict(edits).get(i,old) for i,old in enumerate(initial)),"unrelated writes")
            yield dict(pages=count,layout=layout,changed=2,prepare_reads_B=plan.index_read,
                staged_payload_B=sum(len(v) for k,v in plan.blobs if v[:1]==b"P"),
                staged_index_B=sum(len(v) for k,v in plan.blobs if v[:1]==b"I"),
                flat_index_B=1+32*count,header_B=e.HEADER.size,witness_B=len(plan.after.encode()),
                verification_reads_B=verify,recovery_reads_B=db.read)


def analyze(root):
    rows=process(root)
    tables=defaultdict(list)
    for mode in d.MODES:
        archive,prior=d.observations(mode)
        def add(table,item):
            tables[table].append(dict(mode=mode,**item))
        images={}
        old=None
        for stage,plan,db in d.history(mode,archive):
            images[stage]=deepcopy(db)
            if old is not None: add("process",process_rows(rows,mode,stage,plan))
            add("damage",dict(stage=stage,**truncate(db,plan.after)))
            add("storage",dict(stage=stage,epoch=plan.after.epoch,changed=len(d.changes(old,archive[stage])),
                full_B=sum(map(len,archive[stage])),objects=len(plan.blobs),
                prepared_B=sum(len(v) for _,v in plan.blobs),witness_B=len(plan.after.encode()),
                stored_B=sum(len(v) for v in db.objects.values())))
            old=archive[stage]
        for row in capture(mode,archive,prior,images): add("capture",row)
        for row in witnesses(mode,images,archive): add("faults",row)
        add("handoff",handoff(mode,archive))
        for row in ownership(mode,archive): add("ownership",row)
        actual=archive["natural"]
        natural=next(r for r in prior["stock"] if r["stage"]=="natural")
        add("observation",dict(surplus=natural["surplus"],barrel=natural["barrel"],product=natural["product"],
                equals_player_cut=int(actual==archive["player"]),trusted_as_commit=0))
        if mode=="sprint": tables["scale"].extend(scale(archive))
    check(len(rows)==sum(r["processes"] for r in tables["process"]),"unexplained process outcome")
    return tables


def report(root,out):
    write(analyze(root),out)


if __name__=="__main__":
    cli(report)
