package chronon.live;

import java.util.*;
import java.util.zip.CRC32C;

/** Clocked press. All IDs are logical addresses. A paid test reserve is confined to [ports,ports+n). */
final class Ledger {
    static final int LIMIT=100_000_000, MAGIC=0x43480401;
    final int ports,n,groups;
    final int[] routes;
    private final TreeMap<Integer,Integer> delta=new TreeMap<>();
    private final TreeSet<Integer> pending=new TreeSet<>();
    long admitted,delivered;
    int wave;

    Ledger(int ports,int n,int groups) {
        require(ports>=1 && ports<=16384 && (n==0 || n==1_000_000 || n==LIMIT)
                && groups>0 && groups<=256 && (n==0?groups==1:n%groups==0));
        this.ports=ports;
        this.n=n;
        this.groups=groups;
        routes=new int[ports];
        for(int i=0;i<ports;i++) routes[i]=i;
    }
    static void require(boolean ok) {
        if (!ok) throw new IllegalStateException("invalid ledger or port transaction");
    }
    private boolean prepaid(int id) { return id>=ports && id<ports+n; }
    int released(int id) {
        Objects.checkIndex(id,Math.max(ports+n,LIMIT));
        return prepaid(id)?Math.clamp(wave-(id-ports)%groups,0,128):0;
    }
    long production() {
        // Sum clamp(wave-offset,0,128), using the difference of two triangular sums.
        return (ramp(wave)-ramp(wave-128))*(n/groups);
    }
    private long ramp(int x) {
        int k=Math.clamp(x,0,groups);
        return (long)k*x-(long)k*(k-1)/2;
    }
    int waiting(int id) { return pending.contains(id)?1:0; }
    int ready(int id) { return released(id)+delta.getOrDefault(id,0)-waiting(id); }
    boolean accepts(int id) {
        return (!prepaid(id) || released(id)==128) && waiting(id)==0 && ready(id)<128;
    }
    long outstanding() { return production()+admitted-delivered; }
    int work() { return pending.size(); }
    int records() { return delta.size(); }
    void route(int port,int id) {
        Objects.checkIndex(port,ports);
        Objects.checkIndex(id,Math.max(ports+n,LIMIT));
        routes[port]=id;
    }
    boolean startWave() {
        boolean dirty=!pending.isEmpty();
        for (int id:pending) if (delta.get(id)==0) delta.remove(id);
        pending.clear();
        if (n>0 && wave<127+groups) { wave++; dirty=true; }
        return dirty;
    }
    private void shift(int id,int amount) {
        int next=delta.getOrDefault(id,0)+amount;
        if (next==0 && !pending.contains(id)) delta.remove(id); else delta.put(id,next);
    }
    void take(int id) {
        require(accepts(id));
        admitted=Math.incrementExact(admitted);
        pending.add(id);
        shift(id,1);
    }
    void give(int id) {
        require(ready(id)>0);
        delivered=Math.incrementExact(delivered);
        shift(id,-1);
    }

    // Keep the two totals even when opposite transfers cancel out on one lane.
    int[] image() {
        int[] out=new int[11+ports+3*delta.size()];
        out[0]=MAGIC; out[1]=ports; out[2]=n; out[3]=groups; out[4]=wave;
        out[5]=(int)(admitted>>>32); out[6]=(int)admitted;
        out[7]=(int)(delivered>>>32); out[8]=(int)delivered; out[9]=delta.size();
        System.arraycopy(routes,0,out,10,ports);
        int p=10+ports;
        for(var entry:delta.entrySet()) {
            int id=entry.getKey();
            out[p++]=id; out[p++]=entry.getValue(); out[p++]=waiting(id);
        }
        // A newly accepted real unit may exactly offset a previously withdrawn prepaid unit.
        // Preserve the in-flight bit even then.
        for(int id:pending) if(!delta.containsKey(id))
            throw new IllegalStateException("unrepresented pending lane");
        out[p]=checksum(out);
        return out;
    }
    private static int checksum(int[] body) {
        var hash=new CRC32C();
        for(int i=0;i<body.length-1;i++){
            int x=body[i];
            hash.update(x>>>24); hash.update(x>>>16); hash.update(x>>>8); hash.update(x);
        }
        return (int)hash.getValue();
    }
    static Ledger restore(int[] v) {
        require(v.length>=12 && v[0]==MAGIC && v[v.length-1]==checksum(v));
        var b=new Ledger(v[1],v[2],v[3]);
        require(v[9]>=0 && v.length==11L+b.ports+3L*v[9]);
        b.wave=v[4];
        require(b.wave>=0 && b.wave<=(b.n==0?0:b.groups+127));
        b.admitted=((long)v[5]<<32)|Integer.toUnsignedLong(v[6]);
        b.delivered=((long)v[7]<<32)|Integer.toUnsignedLong(v[8]);
        require(b.admitted>=0 && b.admitted<=Long.MAX_VALUE-128L*LIMIT && b.delivered>=0);
        for(int i=0;i<b.ports;i++) b.route(i,v[10+i]);
        long sum=0,withdrawn=0,positive=0;
        int last=-1;
        for(int k=10+b.ports;k<v.length-1;k+=3) {
            int id=v[k],value=v[k+1],w=v[k+2];
            require(id>last && (value!=0 || w==1) && value>=-128 && value<=128 && (w==0 || w==1));
            last=id;
            b.delta.put(id,value);
            if(w==1) {
                require(!b.prepaid(id) || b.released(id)==128);
                b.pending.add(id);
            }
            require(b.ready(id)>=0 && b.ready(id)+w<=128);
            sum+=value;
            withdrawn+=Math.max(0,w-value);
            positive+=Math.max(w,value);
        }
        require(sum==b.admitted-b.delivered && withdrawn<=b.delivered && positive<=b.admitted);
        return b;
    }
}
