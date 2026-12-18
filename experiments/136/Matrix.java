package line;

import chronon.host.*;

/** Read eight physical lanes, advance three byte columns and publish before every external observer. */
public final class Matrix {
    private static final long LOW=0x0101010101010101L;
    private final Engine reference;
    private final Gate gate;
    private final long before,after;
    private long a,b,p,power;
    private Ports ports;
    public int reads,probes,batches,made,canceled;

    private static long bit(int i) { return 1L<<(8*java.util.Objects.checkIndex(i,8)); }
    private static int get(long col,int i) { return (int)(col>>>(8*i)&255); }
    private static long spread(int mask) {
        if ((mask&~255)!=0) throw new IllegalArgumentException("subscription");
        long v=0;
        for (;mask!=0;mask&=mask-1) v|=bit(Integer.numberOfTrailingZeros(mask));
        return v;
    }

    public Matrix(Gate g,char mode,long initial) {
        gate=g;
        reference=mode=='P'?new Engine(g,mode,initial):null;
        if (reference!=null) { before=after=0; return; }
        if (mode!='C' || initial>>>32!=0) throw new IllegalArgumentException("mode or phase");
        before=spread(g.beforeMask());
        after=spread(g.afterMask());
        for (int i=0;i<8;i++) {
            long v=initial>>>(4*i)&15;
            if (v>8) throw new IllegalArgumentException("range");
            p|=v*bit(i);
        }
    }
    public long save() {
        if (reference!=null) return reference.save();
        if (ports!=null) throw new IllegalStateException("not a tick boundary");
        long v=0;
        for (int i=0;i<8;i++) v|=(long)get(p,i)<<(4*i);
        return v;
    }
    private void load(int i) {
        long m=bit(i);
        int x=ports.input(i),y=ports.output(i);
        if (x<0 || y<0 || x>64 || y>64) throw new IllegalStateException("inventory");
        a=(a&~(255*m))|x*m;
        b=(b&~(255*m))|y*m;
        power=(power&~m)|(ports.powered(i)?m:0);
        if (x==0) p&=~(255*m);
        reads++;
    }

    private final class View implements Gate.Frame {
        private final Thread owner=Thread.currentThread();
        private boolean live=true;
        private int lane(int i) {
            if (Thread.currentThread()!=owner || !live) throw new IllegalStateException("expired");
            return java.util.Objects.checkIndex(i,8);
        }
        public int progress(int i) { return get(p,lane(i)); }
        public int input(int i) { return get(a,lane(i)); }
        public int output(int i) { return get(b,lane(i)); }
        public void transfer(int from,int to) {
            if (lane(from)==lane(to) || input(from)==0 || input(to)==64) throw new IllegalStateException("move");
            ports.replaceInput(from,input(from)-1);
            ports.replaceInput(to,input(to)+1);
            load(from);
            load(to);
        }
        public void block(int i,boolean blocked) {
            ports.swapReserve(lane(i),blocked);
            load(i);
        }
    }

    // No intervening calls are allowed inside these physical pairs. No retry after a partial commit.
    private void commit(long done) {
        a-=done;
        b+=done;
        p&=~(255*done);
        while (done!=0) {
            int i=Long.numberOfTrailingZeros(done)/8;
            ports.replaceInput(i,get(a,i));
            ports.replaceOutput(i,get(b,i));
            made|=1<<i;
            done&=done-1;
        }
    }
    private void observed(long m) {
        int i=Long.numberOfTrailingZeros(m)/8;
        probes++;
        if ((m&before)!=0) {
            View view=new View();
            try {
                if (gate.before(view,i)) { canceled|=1<<i; return; }
            } finally { view.live=false; }
        }
        if (get(a,i)==0 || get(b,i)==64 || get(p,i)!=8 || (power&m)==0) return;
        commit(m);
        if ((m&after)!=0) {
            View view=new View();
            try { gate.after(view,i); }
            finally { view.live=false; }
        }
    }
    public void tick(Ports world) {
        if (reference!=null) {
            reference.tick(world);
            reads=reference.reads;
            made=reference.made;
            canceled=reference.canceled;
            probes=reference.probes;
            return;
        }
        if (ports!=null) throw new IllegalStateException("nested");
        ports=world;
        reads=probes=batches=made=canceled=0;
        for (int i=0;i<8;i++) load(i);
        long left=LOW;
        while (left!=0) {
            batches++;
            // Recompute the unvisited suffix after each possibly mutating callback.
            long on=power&left&((a+127*LOW)>>>7);
            long due=on&~(b>>>6)&((p+LOW)>>>3);
            long stop=Long.lowestOneBit(due&(before|after));
            long prefix=left&(stop|(stop-1));
            p+=on&prefix&~(p>>>3);
            commit(due&(stop-1));
            left&=~prefix;
            if (stop!=0) observed(stop);
        }
        ports=null;
    }
}
