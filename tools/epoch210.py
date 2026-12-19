"""Single-writer, immutable page prototype. Caller owns the complete write set and witness.

Neither the directory adapter nor the same-machine witness provides power-loss durability
or an independent rollback boundary. No writes are made to Minecraft installations.
"""
from dataclasses import dataclass
from hashlib import sha256
import os
from pathlib import Path
from struct import Struct

FANOUT=16
ZERO=bytes(32)
HEADER=Struct(">4s16sQI32s32s")  # format, stream, epoch, pages, preceding root, tree
TOKEN=Struct(">4s16sQ32s")
MAX_PAGES=1<<20


class Refused(ValueError):
    pass


def require(condition,reason):
    if not condition:
        raise Refused(reason)


def digest(data):
    return sha256(data).digest()


@dataclass(frozen=True)
class Receipt:
    stream: bytes
    epoch: int
    root: bytes

    def encode(self):
        require(type(self.stream) is bytes and len(self.stream)==16 and
                0<self.epoch<2**64 and type(self.root) is bytes and len(self.root)==32,"receipt")
        data=TOKEN.pack(b"E210",self.stream,self.epoch,self.root)
        return data+digest(data)

    @classmethod
    def parse(cls,raw):
        require(isinstance(raw,bytes) and len(raw)==TOKEN.size+32 and digest(raw[:-32])==raw[-32:],
                "missing or torn witness")
        magic,stream,epoch,root=TOKEN.unpack(raw[:-32])
        require(magic==b"E210" and epoch>0,"receipt")
        return cls(stream,epoch,root)


class Memory:
    def __init__(self):
        self.objects={}
        self.witness=None

    def get(self,key):
        return self.objects.get(key)

    def empty(self):
        return not self.objects and self.witness is None

    def put(self,key,data):
        require(self.objects.setdefault(key,data)==data,"existing blob changed")

    def token(self):
        return self.witness

    def publish(self,raw,hook):
        hook("witness_staged")
        self.witness=raw


class Directory:
    """For private test directories, one writer only. Atomic replacement, no device flush."""
    def __init__(self,base):
        self.data=Path(base)/"data"
        self.authority=Path(base)/"authority"
        self.data.mkdir(exist_ok=True)
        self.authority.mkdir(exist_ok=True)

    def get(self,key):
        try:
            return (self.data/key.hex()).read_bytes()
        except FileNotFoundError:
            return None

    def empty(self):
        return not any(self.data.iterdir()) and not any(self.authority.iterdir())

    def put(self,key,data):
        prior=self.get(key)
        if prior is not None:
            require(prior==data,"existing blob changed")
            return
        tmp=self.data/"pending"
        tmp.write_bytes(data)
        os.replace(tmp,self.data/key.hex())

    def token(self):
        try:
            return (self.authority/"receipt").read_bytes()
        except FileNotFoundError:
            return None

    def publish(self,raw,hook):
        tmp=self.authority/"pending"
        tmp.write_bytes(raw)
        hook("witness_staged")
        os.replace(tmp,self.authority/"receipt")


def load(db,key):
    data=db.get(key)
    require(data is not None,"missing page")
    require(digest(data)==key,"substituted page")
    return data


def capacity(n):
    require(type(n) is int and 0<n<=MAX_PAGES,"page count")
    width=1
    while width<n: width*=FANOUT
    return width


def header(db,receipt):
    data=load(db,receipt.root)
    require(len(data)==HEADER.size,"header length")
    magic,stream,epoch,n,prev,tree=HEADER.unpack(data)
    require(magic==b"C210" and stream==receipt.stream and epoch==receipt.epoch and
            (prev==ZERO)==(epoch==1),"header")
    return n,tree


def children(data,n,child_width):
    count=(n+child_width-1)//child_width
    require(data[:1]==b"I" and len(data)==1+32*count,"index format")
    return [data[i:i+32] for i in range(1,len(data),32)]


def read_pages(db,receipt):
    """Verify reachable state, including inherited pages. No historic log replay."""
    n,root=header(db,receipt)
    out=[]
    def walk(key,count,width):
        data=load(db,key)
        if width==1:
            require(data[:1]==b"P","leaf format")
            out.append(data[1:])
            return
        step=width//FANOUT
        for i,k in enumerate(children(data,count,step)):
            walk(k,min(count-i*step,step),step)
    walk(root,n,capacity(n))
    return tuple(out)


def recover(db,stream,expected=None):
    """A surviving authoritative witness is mandatory. No scanning for an older valid root."""
    receipt=Receipt.parse(db.token())
    require(receipt.stream==stream,"wrong stream")
    require(expected is None or expected==receipt,"wrong confirmed root")
    return receipt,read_pages(db,receipt)


@dataclass(frozen=True)
class Plan:
    before: Receipt | None
    after: Receipt
    blobs: tuple
    index_read: int


def prepare(db,stream,n,before,writes):
    """Freeze a complete write set. Slot identities are established by the stream's schema."""
    width=capacity(n)
    require(type(stream) is bytes and len(stream)==16,"stream")
    changed={}
    for i,value in writes:
        require(type(i) is int and 0<=i<n and i not in changed,"slot")
        require(isinstance(value,(bytes,bytearray)),"page type")
        changed[i]=bytes(value)
    blobs={}
    index_read=0
    if before is None:
        require(len(changed)==n and db.empty(),"initial state")
        root=None
        epoch=1
    else:
        require(before.stream==stream and before.encode()==db.token(),"stale base")
        prior_count,root=header(db,before)
        require(prior_count==n,"schema change")
        epoch=before.epoch+1
        index_read+=HEADER.size

    def seal(data,old):
        key=digest(data)
        if key!=old: blobs[key]=data
        return key

    def patch(old,count,width,edits):
        nonlocal index_read
        if not edits: return old
        if width==1: return seal(b"P"+edits[0],old)
        step=width//FANOUT
        if old is None:
            ids=[None]*((count+step-1)//step)
        else:
            data=load(db,old)
            index_read+=len(data)
            ids=children(data,count,step)
        by_child={}
        for i,value in edits.items():
            k,pos=divmod(i,step)
            by_child.setdefault(k,{})[pos]=value
        for k,group in sorted(by_child.items()):
            ids[k]=patch(ids[k],min(count-k*step,step),step,group)
        return seal(b"I"+b"".join(ids),old)

    tree=patch(root,n,width,changed)
    key=seal(HEADER.pack(b"C210",stream,epoch,n,before.root if before else ZERO,tree),None)
    return Plan(before,Receipt(stream,epoch,key),tuple(blobs.items()),index_read)


def commit(db,plan,hook=lambda _:None):
    """Serialize writers externally. Lost replies may retry the same plan, never the gameplay."""
    current=db.token()
    next_token=plan.after.encode()
    if current==next_token:
        recover(db,plan.after.stream,plan.after)
        return "already"
    if plan.before is None:
        # Missing witness after initialization is not permission to replay an old bootstrap.
        require(db.empty(),"orphaned store")
    require(current==(plan.before.encode() if plan.before else None),"stale base")
    require((plan.after.epoch==1 if plan.before is None else
             plan.after.stream==plan.before.stream and plan.after.epoch==plan.before.epoch+1),
            "invalid successor")
    for i,(key,data) in enumerate(plan.blobs):
        require(digest(data)==key,"plan changed")
        db.put(key,data)
        hook(f"blob_{i}")
    # Do not certify a new generation that inherited an unavailable page.
    read_pages(db,plan.after)
    prev=HEADER.unpack(load(db,plan.after.root))[-2]
    require(prev==(plan.before.root if plan.before else ZERO),"unrelated generation")
    hook("verified")
    require(db.token()==current,"writer overlap")
    db.publish(next_token,hook)
    hook("published")
    return "committed"
