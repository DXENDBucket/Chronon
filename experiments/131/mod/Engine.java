package line;

import chronon.host.*;

/** The byte reference polls each station. The packed path stops at observable deliveries only. */
public final class Engine {
    private static final long LOW=0x11111111L;
    private final Gate gate;
    private final long before,after;
    private final boolean eager;
    private final byte[] scalar;
    private final int[] input=new int[8],output=new int[8];
    private long word,on,open;
    private Ports ports;
    public int made,canceled,reads,probes,batches;

    public Engine(Gate gate,char mode,long initial) {
        this.gate=gate;
        before=spread(gate.beforeMask());
        after=spread(gate.afterMask());
        scalar=mode=='P'?new byte[8]:null;
        eager=mode=='X'; // deliberate negative, not a supported policy
        if ("PCX".indexOf(mode)<0 || initial>>>32!=0) throw new IllegalArgumentException();
        for (int i=0;i<8;i++) put(i,(int)(initial>>>(4*i)&15));
    }
    private static long bit(int i) { return 1L<<(4*java.util.Objects.checkIndex(i,8)); }
    private static long spread(int mask) {
        if ((mask&~255)!=0) throw new IllegalArgumentException("mask");
        long bits=0;
        for (;mask!=0;mask&=mask-1) bits|=bit(Integer.numberOfTrailingZeros(mask));
        return bits;
    }
    private int get(int i) { return scalar==null?(int)(word>>>(4*i)&15):scalar[i]; }
    private void put(int i,int value) {
        if (value<0 || value>8) throw new IllegalArgumentException("progress");
        if (scalar==null) word=(word&~(15*bit(i)))|value*bit(i);
        else scalar[i]=(byte)value;
    }
    public long save() {
        if (ports!=null) throw new IllegalStateException("not a tick boundary");
        if (scalar==null) return word;
        long bits=0;
        for (int i=0;i<8;i++) bits|=scalar[i]*bit(i);
        return bits;
    }
    private void read(int i) {
        reads++;
        int a=ports.input(i),b=ports.output(i);
        if (a<0 || a>64 || b<0 || b>64) throw new IllegalStateException("inventory");
        input[i]=a;
        output[i]=b;
        long m=bit(i);
        on=(on&~m)|((a!=0 && ports.powered(i))?m:0);
        open=(open&~m)|(b<64?m:0);
        if (a==0) put(i,0);
    }

    private final class Access implements Gate.Frame {
        private final Thread owner=Thread.currentThread();
        private boolean live=true;
        private int lane(int i) {
            if (owner!=Thread.currentThread() || !live) throw new IllegalStateException("expired frame");
            return java.util.Objects.checkIndex(i,8);
        }
        public int progress(int i) { return get(lane(i)); }
        public int input(int i) { return input[lane(i)]; }
        public int output(int i) { return output[lane(i)]; }
        public void transfer(int a,int b) {
            if (lane(a)==lane(b) || input[a]==0 || input[b]>=64) throw new IllegalStateException("transfer");
            ports.replaceInput(a,input[a]-1);
            ports.replaceInput(b,input[b]+1);
            read(a);
            read(b);
        }
        public void block(int i,boolean full) {
            ports.swapReserve(lane(i),full);
            read(i);
        }
    }
    private void deliver(int i) {
        long m=bit(i);
        if ((before&m)!=0) {
            Access frame=new Access();
            boolean cancel;
            try { cancel=gate.before(frame,i); }
            finally { frame.live=false; }
            if (cancel) { canceled|=1<<i; return; }
        }
        if (scalar!=null) read(i);
        if ((on&open&m)==0 || get(i)!=8) return;
        ports.replaceInput(i,input[i]-1);
        ports.replaceOutput(i,output[i]+1);
        put(i,0);
        made|=1<<i;
        input[i]--;
        output[i]++;
        if (input[i]==0) on&=~m;
        if (output[i]==64) open&=~m;
        if ((after&m)!=0) {
            Access frame=new Access();
            try { gate.after(frame,i); }
            finally { frame.live=false; }
        }
    }
    public void tick(Ports p) {
        if (ports!=null) throw new IllegalStateException("nested tick");
        ports=p;
        made=canceled=reads=probes=batches=0;
        for (int i=0;i<8;i++) read(i);
        if (scalar!=null) {
            for (int i=0;i<8;i++) {
                read(i);
                if ((on&bit(i))==0) continue;
                put(i,Math.min(8,get(i)+1));
                if (get(i)==8 && output[i]<64) { probes++; deliver(i); }
            }
        } else {
            long left=LOW;
            while (left!=0) {
                batches++;
                long due=left&on&open&((word>>>3)|(word&(word>>>1)&(word>>>2)));
                long stop=Long.lowestOneBit(due&(before|after));
                long prefix=eager?left:left&(stop|(stop-1));
                word+=prefix&on&~(word>>>3);
                for (long emit=due&prefix;emit!=0;emit&=emit-1) {
                    int i=Long.numberOfTrailingZeros(emit)>>>2;
                    if ((bit(i)&(before|after))!=0) probes++;
                    deliver(i);
                }
                left&=~prefix;
            }
        }
        ports=null;
    }
}
