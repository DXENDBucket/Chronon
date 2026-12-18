package chronon.live;

import java.util.Arrays;

/**
 * A closed bank whose ports are bound to identity routes and own contiguous addresses.
 * Inputs belong to the same bank for its entire life. The prepaid cohort is disjoint.
 * Mutable words below are never handed to the host.
 */
final class Dense extends Ledger {
    static final int FORMAT=0x43480444;
    private final int[] counts,cooking;
    private int work,live;

    Dense(int ports,int n,int groups) {
        super(ports,n,groups);
        require(ports%32==0);
        counts=new int[ports/4];
        cooking=new int[ports/32];
    }
    @Override void route(int i,int id) { require(i==id && i>=0 && i<ports); }
    @Override int work() { return work; }
    @Override int records() { return live; }
    private int stock(int id) { return (counts[id>>>2]>>>((id&3)*8))&255; }
    @Override int waiting(int id) { return id>=ports?0:(cooking[id>>>5]>>>(id&31))&1; }
    @Override int ready(int id) { return id>=ports?released(id):stock(id)-waiting(id); }
    @Override boolean accepts(int id) { return id>=0 && id<ports && waiting(id)==0 && stock(id)<128; }

    @Override boolean startWave() {
        boolean changed=work>0;
        if(changed) {
            Arrays.fill(cooking,0);
            work=0;
        }
        return super.startWave() || changed;
    }
    @Override void take(int id) {
        require(accepts(id));
        admitted=Math.incrementExact(admitted);
        if(stock(id)==0) live++;
        counts[id>>>2]+=1<<((id&3)*8);
        cooking[id>>>5]|=1<<(id&31);
        work++;
    }
    @Override void give(int id) {
        require(id<ports && ready(id)>0);
        delivered=Math.incrementExact(delivered);
        if(stock(id)==1) live--;
        counts[id>>>2]-=1<<((id&3)*8);
    }
    @Override int[] image() {
        int[] h=new int[10+counts.length+cooking.length];
        h[0]=FORMAT; h[1]=ports; h[2]=n; h[3]=groups; h[4]=wave;
        h[5]=(int)(admitted>>>32); h[6]=(int)admitted;
        h[7]=(int)(delivered>>>32); h[8]=(int)delivered;
        System.arraycopy(counts,0,h,9,counts.length);
        System.arraycopy(cooking,0,h,9+counts.length,cooking.length);
        h[h.length-1]=checksum(h);
        return h;
    }
    static Dense read(int[] v) {
        require(v.length>=10 && v[0]==FORMAT && checksum(v)==v[v.length-1]);
        var b=new Dense(v[1],v[2],v[3]);
        require(v.length==10+b.counts.length+b.cooking.length);
        b.wave=v[4];
        require(b.wave>=0 && b.wave<=(b.n==0?0:127+b.groups));
        b.admitted=((long)v[5]<<32)|Integer.toUnsignedLong(v[6]);
        b.delivered=((long)v[7]<<32)|Integer.toUnsignedLong(v[8]);
        require(b.admitted>=0 && b.admitted<=Long.MAX_VALUE-128L*LIMIT && b.delivered>=0);
        System.arraycopy(v,9,b.counts,0,b.counts.length);
        System.arraycopy(v,9+b.counts.length,b.cooking,0,b.cooking.length);
        int sum=0;
        for(int i=0;i<b.ports;i++) {
            int q=b.stock(i);
            require(q<=128 && b.ready(i)>=0);
            sum+=q;
            b.work+=b.waiting(i);
            if(q>0) b.live++;
        }
        require(sum==b.admitted-b.delivered);
        return b;
    }

    static void differential() {
        var rng=new java.util.Random(184);
        Ledger a=new Ledger(64,LIMIT,128);
        Dense b=new Dense(64,LIMIT,128);
        for(int k=0;k<1024;k++) {
            require(a.startWave()==b.startWave());
            for(int i=0;i<64;i++) {
                if(i>1 && rng.nextBoolean() && a.ready(i)>0) { a.give(i); b.give(i); }
                require(a.accepts(i)==b.accepts(i));
                if((i<2 || rng.nextBoolean()) && a.accepts(i)) { a.take(i); b.take(i); }
                require(a.waiting(i)==b.waiting(i) && a.ready(i)==b.ready(i));
            }
            a=Ledger.restore(a.image());
            b=read(b.image());
            require(a.outstanding()==b.outstanding() && a.records()==b.records() && a.work()==b.work());
        }
        require(b.ready(0)==128 && !b.accepts(0));
        int[] bad=b.image();
        bad[9]^=1;
        try { read(bad); throw new AssertionError(); } catch(IllegalStateException ok) { }
        try { b.route(0,1); throw new AssertionError(); } catch(IllegalStateException ok) { }
    }
}
