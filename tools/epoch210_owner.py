"""Closed-owner model for capture. Slot versions come from the writer, never from a file timestamp."""
from dataclasses import dataclass

from epoch210 import prepare,require


@dataclass(frozen=True)
class Page:
    number: int
    value: bytes


@dataclass(frozen=True)
class Cut:
    authority: object
    sequence: int
    pages: tuple
    dirty: tuple

    def pin(self,observations):
        # Identity binds bytes to the writer's exact revision. No relabelling by a reader.
        # This small oracle checks every slot. The sparse tree cost excludes this check.
        require(len(self.pages)==len(observations) and
                all(got is expected for got,expected in zip(observations,self.pages)),
                "wrong owner version")
        return tuple((i,self.pages[i].value) for i in self.dirty)

    def plan(self,db,stream,before,prior):
        if prior is None:
            require(before is None and self.sequence==1,"missing owner history")
        else:
            require(self.authority is prior.authority and self.sequence==prior.sequence+1 and
                    before is not None and before.epoch==prior.sequence,"missing owner history")
        return prepare(db,stream,len(self.pages),before,self.pin(self.pages))


class Owner:
    """Updates are authoritative, copy-on-write and single-threaded. No mutable references escape."""
    def __init__(self,initial):
        self.authority=object()
        self.pages=[Page(1,bytes(v)) for v in initial]
        self.dirty=set(range(len(self.pages)))
        self.sequence=0
        self.closed=True

    def unknown_access(self):
        # An alias may outlive this transaction. Rebuilding from an authoritative cut
        # is required before the fast path can be enabled again.
        self.closed=False

    def replace(self,slot,value):
        require(type(slot) is int and 0<=slot<len(self.pages),"unknown slot")
        old=self.pages[slot]
        self.pages[slot]=Page(old.number+1,bytes(value))
        self.dirty.add(slot)

    def freeze(self):
        require(self.closed,"untracked mutation possible")
        self.sequence+=1
        cut=Cut(self.authority,self.sequence,tuple(self.pages),tuple(sorted(self.dirty)))
        self.dirty.clear()
        return cut
