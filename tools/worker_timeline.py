"""Integrate simultaneous worker counts over arbitrary half-open intervals."""
from bisect import bisect_right
from collections import Counter


class Timeline:
    """For each query, return (active at entry, time at each concurrency level).

    Each worker must have disjoint intervals. Ties at a boundary are resolved as
    [start, stop), including a job that starts exactly at the observation time.
    """
    def __init__(self,spans,limit):
        if limit<1:
            raise ValueError("invalid concurrency")
        self.limit=limit
        previous={}
        events=Counter()
        for a,b,worker in sorted(spans):
            if a>=b or previous.get(worker,a)>a:
                raise ValueError("invalid interval or overlapping jobs on the same worker")
            previous[worker]=b
            events[a]+=1
            events[b]-=1
        self.times=sorted(events)
        self.records=[]
        total=[0]*(limit+1)
        count=0
        last=self.times[0] if events else 0
        self.origin=last
        for t in self.times:
            total[count]+=t-last
            count+=events[t]
            if not 0<=count<=limit:
                raise ValueError("too many simultaneous jobs")
            self.records.append((count,tuple(total)))
            last=t

    def prefix(self,t):
        i=bisect_right(self.times,t)-1
        if i<0:
            return 0,[t-self.origin]+[0]*self.limit
        level,base=self.records[i]
        duration=list(base)
        duration[level]+=t-self.times[i]
        return level,duration

    def query(self,a,b):
        if a>=b:
            raise ValueError("empty query")
        level,first=self.prefix(a)
        _,last=self.prefix(b)
        return level,tuple(y-x for x,y in zip(first,last))
