"""A closed single-writer slot page and a small experimental binary format."""
from struct import Struct
from zlib import crc32

WORD=Struct("<H")
PAIR=Struct("<HH")
HEAD=Struct("<2sBIIHHHH")  # magic, mode, epoch, cut, slots, descriptors, two change counts
CRC=Struct("<I")
FULL=128
ROWS=16
EMPTY,LIST,MASK,DENSE=range(4)


def check(value,message):
    if not value:
        raise ValueError(message)


def frame(mode,epoch,cut,n,d,a,b,body):
    data=HEAD.pack(b"P1",mode,epoch,cut,n,d,a,b)+body
    return data+CRC.pack(crc32(data))


def layout(n,k,width):
    if not k:
        return 0,EMPTY
    return min(((2+width)*k,LIST),((n+7)//8+width*k,MASK),(width*n,DENSE))


def encode(n,indices,mode,read):
    if mode==DENSE:
        return b"".join(read(i) for i in range(n))
    if mode==LIST:
        return b"".join(WORD.pack(i)+read(i) for i in sorted(indices))
    if mode==MASK:
        bits=bytearray((n+7)//8)
        for i in indices:
            bits[i//8]|=1<<(i%8)
        return bytes(bits)+b"".join(read(i) for i in sorted(indices))
    return b""


def palette(names):
    check(0<len(names)<=65535 and len(set(names))==len(names),"dictionary")
    check(all(isinstance(s,bytes) and 0<len(s)<=65535 for s in names),"descriptor")
    return b"".join(WORD.pack(len(name))+name for name in names)


class Page:
    """Slot zero is legal. Descriptor zero is reserved for an empty slot."""
    def __init__(self,n,names,epoch=1):
        check(0<n<=65535 and 0<epoch<2**32,"shape")
        self.names=tuple(names)
        self.dictionary=palette(self.names)
        self.n,self.epoch,self.cut=n,epoch,0
        self.kinds=bytearray(2*n)
        self.counts=bytearray(2*n)
        self.old={}
        self.writes=self.boxes=0

    def get(self,i):
        check(0<=i<self.n,"slot")
        return WORD.unpack_from(self.kinds,2*i)[0],WORD.unpack_from(self.counts,2*i)[0]

    def put(self,i,key,count):
        check(type(key) is int and type(count) is int and 0<=key<=len(self.names)
              and 0<=count<=65535 and bool(key)==bool(count),"value")
        self.old.setdefault(i,self.get(i))
        WORD.pack_into(self.kinds,2*i,key)
        WORD.pack_into(self.counts,2*i,count)
        self.writes+=1

    def box(self,i):
        key,count=self.get(i)
        self.boxes+=1
        return dict(name=self.names[key-1] if key else None,count=count)

    @classmethod
    def load(cls,names,slots,epoch=1):
        page=cls(len(slots),names,epoch)
        for i,(key,count) in enumerate(slots):
            page.put(i,key,count)
        page.old.clear()
        page.writes=0
        return page

    def move(self,src,dst,amount,capacity,product=None):
        a,x=self.get(src)
        b,y=self.get(dst)
        key=product if product is not None else a
        check(type(amount) is int and type(key) is int and src!=dst and 0<key<=len(self.names) and b in (0,key)
              and 0<amount<=x and y+amount<=capacity<=65535,"transfer")
        self.put(src,a if x>amount else 0,x-amount)
        self.put(dst,key,y+amount)

    def snapshot(self,indexed=False):
        check(not self.old,"seal before snapshot")
        if indexed:
            occupied=[i for i in range(self.n) if self.get(i)[0]]
            size,mode=layout(self.n,len(occupied),4)
            if size<4*self.n:
                body=encode(self.n,occupied,mode,lambda i:PAIR.pack(*self.get(i)))
                return frame(FULL|ROWS|mode,self.epoch,self.cut,self.n,len(self.names),len(occupied),0,
                             self.dictionary+body)
        return frame(FULL,self.epoch,self.cut,self.n,len(self.names),self.n,self.n,
                     self.dictionary+self.kinds+self.counts)

    def seal(self):
        """Always advance the cut, including changes undone before this observation."""
        check(self.cut<2**32-1,"new epoch required")
        a,b=set(),set()
        for i,(key,count) in self.old.items():
            k,c=self.get(i)
            if k!=key:
                a.add(i)
            if c!=count:
                b.add(i)
        n=self.n
        union=a|b
        x,u=layout(n,len(a),2)
        y,v=layout(n,len(b),2)
        z,w=layout(n,len(union),4)
        def kind(i):
            return self.kinds[2*i:2*i+2]
        def count(i):
            return self.counts[2*i:2*i+2]
        if z<x+y:
            mode,first,second=ROWS|w,len(union),0
            body=encode(n,union,w,lambda i:kind(i)+count(i))
        else:
            mode,first,second=u|(v<<2),len(a),len(b)
            body=encode(n,a,u,kind)+encode(n,b,v,count)
        packet=frame(mode,self.epoch,self.cut+1,n,len(self.names),first,second,body)
        self.cut+=1
        self.old.clear()
        return packet


class Replica:
    """The subscription fixes an epoch and a minimum cut out of band."""
    def __init__(self,epoch,floor=0):
        check(0<epoch<2**32 and 0<=floor<2**32,"subscription")
        self.epoch,self.floor=epoch,floor
        self.cut=-1
        self.names=self.slots=()

    def accept(self,packet):
        check(len(packet)>=HEAD.size+CRC.size and crc32(packet[:-4])==CRC.unpack(packet[-4:])[0],"crc")
        magic,mode,epoch,cut,n,d,a,b=HEAD.unpack_from(packet)
        check(magic==b"P1" and epoch==self.epoch and cut>=self.floor and cut>self.cut,"stale")
        check(n and d and a<=n and b<=n,"shape")
        pos=HEAD.size

        def take(size):
            nonlocal pos
            pos+=size
            check(pos<=len(packet)-4,"short")
            return packet[pos-size:pos]

        def word():
            return WORD.unpack(take(2))[0]

        def entries(codec,k,width):
            if codec==EMPTY:
                check(not k,"empty")
            elif codec==DENSE:
                for i in range(n):
                    yield i,take(width)
            elif codec==MASK:
                bits=int.from_bytes(take((n+7)//8),"little")
                check(bits.bit_length()<=n and bits.bit_count()==k,"mask")
                for i in range(n):
                    if bits>>i&1:
                        yield i,take(width)
            else:
                last=-1
                for _ in range(k):
                    i=word()
                    check(last<i<n,"index")
                    last=i
                    yield i,take(width)

        if mode&FULL:
            names=tuple(take(word()) for _ in range(d))
            palette(names)
            check(self.cut<0 or (names==self.names and n==len(self.slots)),"schema")
            if mode==FULL:
                check(a==b==n,"full")
                keys=[word() for _ in range(n)]
                counts=[word() for _ in range(n)]
            else:
                check(FULL+ROWS<=mode<=FULL+ROWS+MASK and not b,"indexed")
                keys,counts=[0]*n,[0]*n
                for i,pair in entries(mode&3,a,4):
                    keys[i],counts[i]=PAIR.unpack(pair)
                check(sum(bool(k) for k in keys)==a,"occupancy")
        else:
            check(self.cut>=0 and cut==self.cut+1 and n==len(self.slots) and d==len(self.names),"gap")
            names=self.names
            keys,counts=map(list,zip(*self.slots))
            if mode&ROWS:
                check(ROWS<mode<=ROWS+DENSE and not b,"rows")
                for i,pair in entries(mode&3,a,4):
                    keys[i],counts[i]=PAIR.unpack(pair)
            else:
                check(mode<ROWS,"mode")
                for i,value in entries(mode&3,a,2):
                    keys[i]=WORD.unpack(value)[0]
                for i,value in entries(mode>>2,b,2):
                    counts[i]=WORD.unpack(value)[0]
        check(pos==len(packet)-4,"trailing")
        slots=tuple(zip(keys,counts))
        check(all(key<=d and bool(key)==bool(count) for key,count in slots),"slot value")
        if not mode&FULL:
            changes=[(k!=u,c!=v) for (k,c),(u,v) in zip(slots,self.slots)]
            actual=(sum(x or y for x,y in changes),0) if mode&ROWS else (
                sum(x for x,y in changes),sum(y for x,y in changes))
            check(actual==(a,b),"change count")
        self.cut,self.names,self.slots=cut,names,slots

    def restore(self,epoch):
        check(self.cut>=0 and epoch>self.epoch,"fresh epoch")
        return Page.load(self.names,self.slots,epoch)
