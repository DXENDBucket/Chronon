"""Distinguish lack of delivery from a real use-on that stops before the game mode."""
import place266_report as base
import packet268_runs as d
from place266_report import check,cli,prev

verify=base.audit
KEYS={"packet","enabled","reach","awaiting","allowed","placed","handled"}


def classify(seq):
    check(seq and seq[0][0]=="packet" and seq[-1][0]=="handled","incomplete handler")
    path=seq[1:-1]
    for i,(event,want) in enumerate((("enabled",1),("reach",1),("awaiting",0),("allowed",1))):
        if len(path)==i and i==2:return "face_or_height"
        check(len(path)>i and path[i][0]==event and path[i][1] in (0,1),"gate order")
        if path[i][1]!=want:
            check(len(path)==i+1,"continued after rejection")
            return event
    check(len(path)==5 and path[4][0]=="placed","no original game-mode result")
    return "use"


def audit(tables,j,path,result):
    verify(tables,j,path,result)
    events=prev.parse(path/(j+"-visit.csv.gz"))
    packet=[v for v in events if v["event"] in KEYS]
    actions=[v for v in tables["action"] if v["job"]==j]
    check(len({v["b"] for v in packet if v["event"]=="packet"})==sum(v["event"]=="packet" for v in packet),
          "duplicate input")
    check(all(v["x"] in range(32,225,32) for v in packet),"out of range")
    for act in actions:
        x=act["x"]
        at=next(v for v in events if v["event"]=="order" and v["x"]==x)
        cut=next(v for v in events if v["event"]=="order" and v["ns"]>at["ns"])
        chain=[v for v in packet if v["x"]==x]
        status=classify([(v["event"],v["a"]) for v in chain]) if chain else "unseen"
        check((act["server"]>=0)==(status=="use"),"uncorrelated result")
        key=chain[0] if chain else None
        ack=next((v for v in events if key and v["event"]=="ack" and v["b"]==key["c"] and v["x"]==x),None)
        if key:
            check(key["ns"]>=at["ns"] and key["ns"]<=chain[-1]["ns"] and act["called"]>=0,"input clock")
            check(key["a"]==x*32+21 and float(act["client_x"])==key["a"]/2,"out of position")
        if ack and status in ("use","awaiting"):
            check((ack["ns"]<key["ns"]) if status=="use" else (ack["ns"]>=chain[-1]["ns"]),
                  "unexpected confirm order")
        def delta(v):return v["ns"]-at["ns"] if v else -1
        tables["packet"].append(dict(job=j,x=x,status=status,called=act["called"],
            sequence=key["b"] if key else -1,teleport=key["c"] if key else -1,ack=delta(ack),
            packet=delta(key),handled=delta(chain[-1]) if key else -1,sim=act["sim"],cut=delta(cut),
            server_x=key["a"]/2 if key else "",client_x=act["client_x"],saved=act["saved"]))


def report(root,out):
    prev.report(root,out,d,lambda _:[],extras(),audit)


def extras():
    for j in d.JOBS:
        yield from (f"{j}-{k}" for k in ("proof.csv","actions.csv","player0.bin","player1.bin"))
        yield from (f"{j}-unvisited{i}.{suffix}" for i in (8,9) for suffix in ("txt","bin"))
        yield from (f"{j}-site{i}.bin" for i in range(1,8))


if __name__=="__main__":cli(report)
