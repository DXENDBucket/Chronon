"""Enumerate a single callback or between-turn edit after the last write to a lane."""
from pathlib import Path
from itertools import product
import delta100_report as behavior
from delta100_report import read,check,d

EXP=d.lab.ROOT/"experiments/102"
ACTIONS=("none","read","take","alias","cool","stale","power")


def domain():
    # The first admitted turn comes from a real host transfer. A new item occupies the press.
    base,=read(d.witness.EXP,d.witness)
    control,test=read(d.EXP,d)
    behavior.verify(base,control,test)
    first=test[8*8]
    check((first["input"],first["work"],first["cool"],first["pipe_alias"],first["prior"])==
          (1,0,8,0,0),"replacement")
    for n in range(1,5):
        for target in range(n):
            # Later Finished before the callback owner's own hopper, or a between-turn edit.
            for owner in range(target+1,n):
                for action in ACTIONS:
                    yield n,target,owner,0,action
            for delay,action in product(range(7),ACTIONS):
                yield n,target,n,delay,action


def step(state):
    item,work,cool,power=state
    # A ready hopper must take the slow path. Stop at that boundary.
    return item,work+int(item and power),cool-1,power


def change(s,action):
    item,work,cool,power=s
    if action=="take":
        item,work=0,0
    elif action=="alias":
        item=0
    elif action=="cool":
        cool=1
    elif action=="power":
        power=0
    return item,work,cool,power


def replay(case,rule):
    n,target,owner,delay,action=case
    state=change((1,delay,8-delay,1),action)
    expected=step(state)
    active=action!="power" and (rule=="hit" or action not in ("read","take","cool","alias")
             or (action in ("read","alias") and rule=="writes"))
    result=(1,delay+1,7-delay,1) if active else expected
    # A field broadcast never restores an item. Only compare the two actual writes.
    wrong=active and (result[1:3]!=expected[1:3] or state[2]<=1)
    return dict(n=n,target=target,owner=owner,delay=delay,action=action,rule=rule,
                item=state[0],work=state[1],cool=state[2],transfer=int(state[2]<=1),
                bulk=int(active),host_work=expected[1],written_work=result[1],
                host_decrement=expected[2],written_cool=result[2],wrong=int(wrong))
