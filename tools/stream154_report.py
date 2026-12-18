"""Account the depletion and refill steps even if they overlap an encoding or a pause."""
from types import SimpleNamespace
import stream154_runs as d
from last153_report import check_work
from series150_report import write,cli,tables,history,prior,wide,patch,prev,check


def driver(module,verify=check_work):
    return SimpleNamespace(**vars(module),verify=verify)


def extra(root,exp,large):
    result=tables(root,exp,large)
    edges=[]
    edge_ticks=[]
    with patch.object(d.batch,"annotate",exp.annotate):
        for j,c,rows,clock,enc,gc,_ in history.read(root,prior.driver(exp)):
            (wide.overlay if large else history.overlay)(rows,enc,list(history.clocks(clock,gc)))
            stop=1001 if large else 12281
            timed=rows[121:stop]
            for name,condition in (("depletion",lambda k:k%512==504),("refill",lambda k:k%512==0),
                                   ("regular",lambda k:k%512 not in (0,504))):
                sample=[r for r in timed if r["made"] and condition(r["step"])]
                check(sample,"missing transition")
                edges.append(dict(job=j,kind=name,**prev.stats(sample),
                        encodes=sum(x["encodes"] for x in sample),
                        possible=sum(x["possible"]>0 for x in sample)))
                if name!="regular":
                    edge_ticks.extend(dict(job=j,kind=name,**{key:t[key] for key in
                        ("step","wall_ns","blocks_ns","alloc_B","made","added","encodes","encode_ns",
                         "possible","synced","scans","drained")}) for t in sample)
    return dict(**result,edges=edges,edge_ticks=edge_ticks)


def report(root,out):
    write(extra(root,driver(d),True),out)


if __name__=="__main__":
    cli(report)
