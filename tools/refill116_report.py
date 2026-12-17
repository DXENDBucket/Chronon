"""Compare actual Anvil NBT at the barrier, not a shutdown save or an in-memory tag."""
import refill116_runs as d
from refill116_runs import check,saved
from cross61_report import old,write,cli
from line48_report import inventory,integer

KEYS=("source","hopper","input","progress","out","cool")


def read(root):
    path=root/"runs"
    bins=[f"{j}-{i}.bin" for j in d.JOBS[:2] for i in d.SLOTS]
    meta=old.manifest(path,bins+[j+".csv.gz" for j in d.JOBS])
    check(meta["sources"]==d.sources() and meta["flags"]==d.lab.FLAGS and meta["properties"]==d.lab.PROPS and
          meta["jobs"]==d.JOBS and meta["plans"]=={j:list(map(list,d.plan(j))) for j in d.JOBS}
          and all(saved.digest_map(meta[key],d.JOBS[:2]) for key in ("regions","copies")),"manifest")
    data={}
    for j in d.JOBS:
        rows=d.h.host.records(path/(j+".csv.gz"))
        d.validate(rows,j)
        data[j]=rows
    return data


def unpack(path,j):
    result={}
    for index in d.SLOTS:
        raw=(path/f"{j}-{index}.bin").read_bytes()
        root=saved.nbt.compound(saved.nbt.decode(raw))
        check((integer(root,b"xPos"),integer(root,b"zPos"))==(index%32,index//32),"chunk position")
        typ,(kind,entries)=root[b"block_entities"]
        check(typ==9 and kind==10 and len(entries)==256,"block entities")
        for e in entries:
            x,y,z=[integer(e,k) for k in (b"x",b"y",b"z")]
            check((x//16,z//16)==(index%32,index//32) and x%2==z%2==0 and 4<=y<=7,"station")
            fields=result.setdefault(x//2+16*z,{})
            key,block,item=saved.CELLS[y-4]
            check(key not in fields and e[b"id"]==(8,block.encode()),"duplicate")
            cells=inventory(e)
            check(not cells or set(cells)=={0} and cells[0][0]==item,"slot")
            fields[key]=cells[0][1] if cells else 0
            if y==5:
                fields["progress"]=integer(e,b"Work")
            if y==6:
                fields["cool"]=integer(e,b"TransferCooldown")
    check(set(result)==set(range(1024)),"missing station")
    return result


def state(r):
    return tuple(r[k] for k in KEYS)


def verify(rows,disk):
    for r in rows:
        i,k=r["id"],r["step"]
        if k==13:
            check(state(disk[i])==state(r)==(4,1,1,5,0,3) and r["save_ns"]>0,"checkpoint")
        else:
            check(r["save_ns"]==0,"extra save")
        check(r["updated"] and r["press"]==2*i+1 and r["pipe"]==2*i+2,"ticker order")


def report(root,out):
    data=read(root)
    a,b=[data[j] for j in d.JOBS[:2]]
    fields=(*KEYS,"time","updated","before","after","press","pipe","entering","leaving")
    check(all(all(p[k]==c[k] for k in fields) for p,c in zip(a,b,strict=True)),"live path")
    check(b[13*1024]["bulk"]==5,"shared phase")
    summary=[]
    for j in d.JOBS[:2]:
        disk=unpack(root/"runs",j)
        rows=data[j]
        verify(rows,disk)
        for k in range(41):
            frame=rows[1024*k:1024*(k+1)]
            summary.append(dict(job=j,step=k,bulk=frame[0]["bulk"],save_ns=frame[0]["save_ns"],
                made=sum(r["after"]>0 for r in frame),**{key:sum(r[key] for r in frame) for key in KEYS}))
    write(dict(summary=summary),out)


if __name__=="__main__":
    cli(report)
