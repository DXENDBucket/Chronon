"""Finite interleavings of the 1.21.1 unload handoff. This is not a wall-clock model."""
from collections import deque,defaultdict
from dataclasses import dataclass,field


MODES=("host","reuse","saveEdge","zero","notify","unsafeWake","rank","merge","generation","cancelOld","lostWake",
       "closed","prefix")
NOTIFY=("notify","unsafeWake","rank","lostWake")


@dataclass
class Future:
    previous: object=None
    part: str="pending"
    state: str="pending"
    waiters: list=field(default_factory=list)


@dataclass
class Holder:
    epoch: int=0
    refs: int=0
    futures: list=field(default_factory=lambda:[Future(None,"ok","ok")])
    kind: str="level"


@dataclass(frozen=True)
class Request:
    holder: str
    epoch: int
    ticket: int

    @property
    def name(self):
        return f"{self.holder}.{self.epoch}#{self.ticket}"


def key(h):
    # 'A' and 'a' are distinct objects at one position. X has A's position in a second dimension.
    return ("nether","A") if h=="X" else ("overworld",h.upper())


class Queue:
    def __init__(self,mode="host",trace=False):
        if mode not in MODES:
            raise ValueError(mode)
        self.mode=mode
        self.people=defaultdict(Holder)
        self.pending={}
        self.queue=deque()
        self.parked=defaultdict(list)
        self.edge=defaultdict(list)
        self.hooks={}
        self.t=0
        self.seq=0
        self.effects=[]
        self.trace=[] if trace else None
        self.polls=self.failures=self.removed=self.elided=self.registrations=0
        self.proof_reads=0
        self.stopped=False

    def record(self,verb,*detail):
        if self.trace is not None:
            self.trace.append([self.t,verb,*detail,[r.name for r,_ in self.queue]])

    def effect(self,verb,*detail):
        self.effects.append((self.t,verb,*detail))
        self.record(verb,*detail)

    def hook(self,stage):
        if stage in self.hooks:
            self.run(self.hooks.pop(stage))

    def push(self,r,woken=False):
        if self.mode=="merge" and any(key(x.holder)==key(r.holder) for x,_ in self.queue):
            self.record("merged",r.name)
            return
        if self.mode=="rank" and woken:
            i=next((n for n,(x,_) in enumerate(self.queue) if x.ticket>r.ticket),len(self.queue))
            self.queue.insert(i,(r,True))
        else:
            self.queue.append((r,woken))
        self.record("enqueue",r.name)

    def subscribed(self,r,state):
        if state!="ok":
            self.effect("completion",r.name,state)
        elif self.mode in NOTIFY and self.people[r.holder].refs:
            self.parked[r.holder].append(r)
            self.record("waitZero",r.name)
        else:
            self.push(r,True)

    def arm(self,r,initial=False):
        h=r.holder
        holder=self.people[h]
        seen=holder.refs
        if not initial:
            self.hook("beforeArm"+h)
        f=holder.futures[-1]
        if not initial and self.mode=="zero":
            self.parked[h].append(r)
            self.record("waitZeroOnly",r.name)
            return
        if not initial and self.mode=="saveEdge" and f.state=="ok":
            self.edge[h].append(r)
            self.record("waitNextSave",r.name)
            return
        if not initial and self.mode in NOTIFY and f.state=="ok" and (
                seen if self.mode=="lostWake" else holder.refs):
            self.parked[h].append(r)
            self.record("waitZero",r.name)
            return
        self.registrations+=1
        self.record("subscribe",r.name,len(holder.futures)-1,f.state)
        if f.state=="pending":
            f.waiters.append(r)
        elif f.state=="ok":
            self.push(r)
        else:
            self.effect("completion",r.name,f.state)

    def settle(self,h,index,state):
        futures=self.people[h].futures
        f=futures[index]
        if f.part!="pending": raise ValueError("duplicate future completion")
        f.part=state
        self.record("part",h,index,state)
        # A pending previous Future is combined with the new part. The order
        # below is one explicit completion order, not a general Java guarantee.
        for i in range(index,len(futures)):
            f=futures[i]
            if f.part=="pending" or (f.previous and f.previous.state=="pending"): break
            if f.state!="pending": raise ValueError("settled twice")
            f.state=f.previous.state if f.previous and f.previous.state!="ok" else f.part
            self.record("complete",h,i,f.state)
            for r in f.waiters:
                if f.state=="ok": self.push(r)
                else: self.effect("completion",r.name,f.state)
            f.waiters.clear()
            if i==len(futures)-1:
                for r in self.edge.pop(h,[]): self.subscribed(r,f.state)

    def poll(self):
        r,woken=self.queue.popleft()
        self.polls+=1
        h=r.holder
        holder=self.people[h]
        f=holder.futures[-1]
        self.record("check",r.name,holder.refs,len(holder.futures)-1,f.state)
        if not (self.mode=="unsafeWake" and woken) and (holder.refs or f.state=="pending"):
            self.failures+=1
            self.arm(r)
            return
        pending=self.pending.get(key(h))
        # Vanilla removes by object identity, not by the generation of the callback.
        if pending is None or pending.holder!=h or (self.mode=="generation" and pending!=r):
            self.record("stale",r.name)
            return
        del self.pending[key(h)]
        self.removed+=1
        self.record("slot",r.name,pending.name)
        self.effect("remove",pending.name)
        if holder.kind!="null":
            self.effect("saveCall",pending.name)
            if holder.kind=="level": self.effect("levelUnload",pending.name)
        self.hook("afterRemove"+h)

    def prefix(self,n):
        if self.hooks: return 0
        count=0
        for r,_ in self.queue:
            if count==n: break
            self.proof_reads+=1
            holder=self.people[r.holder]
            if not holder.refs or holder.futures[-1].state!="ok": break
            count+=1
        return count

    def advance(self,n):
        # The input fixes a closed interval of n virtual callback opportunities.
        # No external state changes within it except explicit callback hooks.
        while self.queue and n:
            if self.mode=="prefix" or self.mode=="closed" and n>len(self.queue):
                count=self.prefix(n)
                if count==len(self.queue): count=n
                elif self.mode=="closed": count=0
                if count:
                    self.queue.rotate(-(count%len(self.queue)))
                    self.record("rotate",count)
                    self.elided+=count
                    self.t+=count
                    n-=count
                    if not n: break
            self.poll()
            n-=1
            self.t+=1
        self.t+=n

    def run(self,script):
        for token in script.split():
            op,h=token[0],token[1]
            if op=="p":
                n=int(token[1:])
                if n<=0: raise ValueError(token)
                self.advance(n)
                continue
            holder=self.people[h]
            if op=="d":
                if key(h) in self.pending: raise ValueError("already pending")
                # First-stage selection in aqb.b requires zero references.
                if holder.refs:
                    self.record("dropBlocked",h)
                    continue
                self.seq+=1
                holder.epoch+=1
                r=Request(h,holder.epoch,self.seq)
                self.pending[key(h)]=r
                self.record("drop",r.name)
                self.arm(r,True)
            elif op=="r":
                prior=self.pending.pop(key(h),None)
                if not prior or prior.holder!=h:
                    # A prematurely removed holder cannot be reused. End the
                    # differential at this first impossible scripted input.
                    self.effect("missingOnReturn",h)
                    self.stopped=True
                    return self
                self.effect("reactivate",prior.name)
                if self.mode=="cancelOld":
                    self.queue=deque((r,w) for r,w in self.queue if r!=prior)
                    for f in holder.futures:
                        if prior in f.waiters: f.waiters.remove(prior)
                    self.record("cancelSlot",prior.name)
            elif op in "+-":
                holder.refs+=1 if op=="+" else -1
                if holder.refs<0: raise ValueError("negative reference")
                self.record("refs",h,holder.refs)
                if not holder.refs:
                    for r in self.parked.pop(h,[]):
                        f=holder.futures[-1]
                        if f.state=="pending":
                            self.arm(r,True)
                        else:
                            self.subscribed(r,f.state)
            elif op=="w":
                before=holder.futures[-1]
                holder.futures.append(Future(before if before.state=="pending" else None))
                self.record("replace",h,len(holder.futures)-1)
            elif op in "sxe":
                self.settle(h,int(token[2:]),{"s":"ok","x":"cancel","e":"exception"}[op])
            else:
                raise ValueError(token)
        return self

    def state(self):
        return (self.effects,sorted((k,v.name) for k,v in self.pending.items()))

    def outstanding(self):
        return (len(self.queue),sum(map(len,self.parked.values())),sum(map(len,self.edge.values())),
                sum(len(f.waiters) for h in self.people.values() for f in h.futures))

    def order(self):
        return [x[2] for x in self.effects if x[1]=="remove"]


class ActiveQueue(Queue):
    """Restricted interleavings suggested by #236, not a full ticket or world simulation."""

    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.active={}
        self.known=set()

    def run(self,script):
        for token in script.split():
            op,h=token[:2]
            if op=="p":
                self.advance(int(token[1:]))
                continue
            k=key(h)
            if h not in self.known:
                if k in self.active or k in self.pending: raise ValueError("occupied key")
                self.known.add(h)
                self.active[k]=h
                self.record("active",h)
            if op in "d+-" and self.active.get(k)!=h:
                raise ValueError("not active "+token)
            if op=="d":
                if self.people[h].refs: raise ValueError("drop with references")
                del self.active[k]
            if op=="r" and (k not in self.pending or self.pending[k].holder!=h):
                raise ValueError("not pending "+token)
            super().run(token)
            if op=="r": self.active[k]=h
            if k in self.pending and (k in self.active or self.people[self.pending[k].holder].refs):
                raise ValueError("overlap")
        return self

    def phase(self,drops,allowed):
        # aqb.b can admit the initial 200 even when the supplier refuses.
        # Restrict inputs to this range, then take the queue length snapshot.
        if len(drops)>200 or allowed<0: raise ValueError("unsupported phase")
        for h in drops: self.run("d"+h)
        before=len(self.queue)
        minimum=max(0,before-2000)
        self.record("budget",allowed,minimum)
        self.advance(max(allowed,minimum))
        return before,minimum
