"""Closed service opportunities, plus adverse interactions outside the closed interval."""
from itertools import permutations
from collections import defaultdict
from queue235 import ActiveQueue
from visit255_report import cli,write,check


class Circuit(ActiveQueue):
    def drain(self,budget,enabled=True,*,closing=False,unknown=False):
        self.minimum=max(0,len(self.queue)-2000)
        self.cut=0
        need=streak=0
        for n in range(max(self.minimum,budget)):
            if not self.queue:break
            if (enabled and not self.hooks and not closing and not unknown and not self.pending and
                    streak>0 and n>=self.minimum and n<budget and self.outstanding()[1:]==(0,0,0)):
                if not need:need=len(self.queue);streak=0
                elif need==len(self.queue) and streak>=need:
                    self.cut=n
                    break
            r=self.queue[0][0]
            h=self.people[r.holder]
            # Simulate vanilla check, application and resubmission, including arbitrary model hooks.
            before=self.failures
            self.poll()
            if (self.failures>before and h.refs and h.futures[-1].state=="ok" and
                self.queue and self.queue[-1][0]==r):
                streak+=1
            else:
                need=streak=0
            self.t+=1
        return self

    def head(self):return " ".join(r.name for r,_ in self.queue)


def script(order,op):return " ".join(op+h for h in order)


def enumerate_orders(tables):
    for size in (1,2,3):
        letters="ABC"[:size]
        start=" ".join(script(letters,k) for k in "dr+")
        for issue in permutations(letters):
            for release in permutations(letters):
                after=script(release,"-")+" "+script(issue,"d")
                for n in range(1,11):
                    base,cand=(Circuit().run(start).drain(n,enabled) for enabled in (False,True))
                    check(base.state()==cand.state() and base.outstanding()==cand.outstanding(),"effect before return")
                    a,b=base.head(),cand.head()
                    cut=cand.cut
                    for q in (base,cand):
                        q.run(after).drain(2*size,False)
                        check(q.outstanding()==(0,0,0,0) and not q.pending and q.removed==size,"lost ticket")
                    tables["ordered"].append(dict(size=size,budget=n,issue="".join(issue),release="".join(release),
                        cut=cut,original=a,retained=b,host=" ".join(base.order()),candidate=" ".join(cand.order()),
                        flip=int(base.order()!=cand.order())))


def special(tables):
    def one(name,start,n=9,hook=None,**kw):
        base,cand=Circuit(),Circuit()
        for q in (base,cand):
            q.run(start)
            if hook:q.hooks[hook[0]]=hook[1]
            q.drain(n,q is cand,**kw)
        check(base.state()==cand.state(),"ordinary effects "+name)
        tables["boundary"].append(dict(name=name,budget=n,forced=cand.minimum,host=base.polls,test=cand.polls,
            cut=cand.cut,commits=cand.removed,queue=len(cand.queue),future=cand.outstanding()[-1]))
        return cand
    single="dA rA +A"
    one("closed",single)
    one("shutdown",single,closing=True)
    one("unknown",single,unknown=True)
    one("workBehind",single+" dB")
    one("reentry",single+" dB",hook=("afterRemoveB","dC"))
    one("replace",single,hook=("beforeArmA","wA"))
    one("lateReply",single+" wB dB rB +B")
    one("oldReply",single+" wB dB rB +B sB1")
    one("newDependency",single+" wB dB rB +B wB sB1")
    one("fault",single+" wB dB eB1")
    one("cancel",single+" wB dB xB1")
    one("samePosition","dA p1 da")
    one("secondDimension","dA dX rA +A")
    one("duplicate","dA rA dA rA +A")
    one("large",("dA rA "*2003)+"+A",n=0)
    # An old reply can become available during an open interval. It must be polled now.
    q=one("waitThenSignal",single+" wB dB",n=4)
    check(not q.cut,"skipped pending")
    q.run("sB1").drain(3)
    check(q.removed==1,"missed ready")
    # Unproven callbacks can advance time or issue work *after* a complete revolution.
    base,cand=(Circuit().run(single).drain(3,on) for on in (False,True))
    check(cand.cut==2 and base.polls==3,"late insertion witness")
    base.run("dB").drain(2,False)
    cand.run("dB")
    check(base.removed==1 and cand.removed==0,"unexpected extension")
    tables["outside"].append(dict(at=3,late="dB",original=base.removed,open_loop=cand.removed))


def report(root,out):
    tables=defaultdict(list)
    enumerate_orders(tables)
    special(tables)
    check(any(v["flip"] for v in tables["ordered"]),"order example")
    write(tables,out)


if __name__=="__main__":cli(report)
