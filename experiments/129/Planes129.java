package research;

import java.io.*;
import java.lang.management.ManagementFactory;
import java.util.*;
import com.sun.management.ThreadMXBean;

/** Progress only. External input, power and room masks are explicitly charged as common state. */
public final class Planes129 {
    static final int N=61440;
    static final String[] CASES={"closed","aligned","scattered","mixed"};
    static final ThreadMXBean cpu=(ThreadMXBean)ManagementFactory.getThreadMXBean();

    abstract static class State {
        final int n;
        final long[] occupied,power,room;
        long events,finished,hash=1;
        int tick;
        StringBuilder trace; // non-null only for exact differential testing
        boolean edit;

        State(int n) {
            if (n<=0 || (n&63)!=0) throw new IllegalArgumentException("multiple of 64");
            this.n=n;
            occupied=new long[n/64];
            power=new long[n/64];
            room=new long[n/64];
            for (long[] a:new long[][]{occupied,power,room}) Arrays.fill(a,-1L);
        }

        abstract int get(int i);
        abstract void put(int i,int value);
        abstract void run();
        abstract byte[] save();
        abstract void load(byte[] raw);

        void change(int i,int which) {
            int j=i>>>6;
            long bit=1L<<i;
            switch (which) {
                case 0 -> power[j]^=bit;
                case 1 -> room[j]^=bit;
                case 2 -> {
                    occupied[j]^=bit;
                    put(i,0);
                }
                case 3 -> put(i,(occupied[j]&bit)==0 ? 0 : 7);
                default -> throw new AssertionError();
            }
        }

        // Listeners may inspect and mutate both earlier and later lanes. Return to the same cursor.
        void event(int i) {
            events++;
            hash=31*hash+i;
            int next=(i+1)%n,prev=(i+n-1)%n;
            if (trace!=null) trace.append("B").append(i).append('/').append(get(i)).append('/')
                .append(get(next)).append('/').append(get(prev)).append(';');
            if (edit) {
                int code=(int)((i*37L+events*23+tick*7)&15);
                if (code<4) change(next,code);
                if (code>=4 && code<8) change(i,code-4);
                if (code==8) change(prev,2);
                if (code==9) change((i+65)%n,1);
                if (code==10) return; // cancellation leaves work 8
            }
            int j=i>>>6;
            long bit=1L<<i;
            if ((occupied[j]&room[j]&power[j]&bit)==0 || get(i)!=8) return;
            put(i,0);
            finished++;
            hash=31*hash+~i;
            // Each successful completion is replenished immediately in this model.
            if (trace!=null) trace.append("F").append(i).append('/').append(get(i)).append('/')
                .append(get(next)).append(';');
            if (edit && (finished&7)==0) change(next,0);
        }
    }

    static final class Scalar extends State {
        final byte[] work;
        Scalar(int n) { super(n); work=new byte[n]; }
        int get(int i) { return work[i]; }
        void put(int i,int value) { work[i]=(byte)value; }
        void run() {
            for (int i=0;i<n;i++) {
                int j=i>>>6;
                long bit=1L<<i;
                if ((occupied[j]&power[j]&bit)==0) continue;
                if (work[i]<8) work[i]++;
                if (work[i]==8 && (room[j]&bit)!=0) event(i);
            }
        }
        byte[] save() { return work.clone(); }
        void load(byte[] raw) { System.arraycopy(raw,0,work,0,n); }
    }

    static final class Planes extends State {
        final long[] data;
        boolean premature;

        Planes(int n) { super(n); data=new long[n/16]; }
        int get(int i) {
            int k=(i>>>6)*4;
            return (int)((data[k]>>>i)&1 | (data[k+1]>>>i&1)<<1 |
                (data[k+2]>>>i&1)<<2 | (data[k+3]>>>i&1)<<3);
        }
        void put(int i,int value) {
            int k=(i>>>6)*4;
            long bit=1L<<i;
            for (int p=0;p<4;p++) data[k+p]=(data[k+p]&~bit)|((long)(value>>>p&1)<<i);
        }
        void run() {
            for (int j=0;j<n/64;j++) {
                int k=j*4;
                long remaining=-1L;
                while (remaining!=0) {
                    long a=data[k],b=data[k+1],c=data[k+2],d=data[k+3];
                    long on=remaining&occupied[j]&power[j];
                    long due=on&room[j]&(d|(a&b&c));
                    long one=due&-due;
                    // Include exactly the prefix up to the next observable operation.
                    long prefix=premature?remaining:remaining&(one|(one-1));
                    long inc=prefix&on&~d;
                    if (inc!=0) {
                        data[k]=a^inc;
                        data[k+1]=b^(inc&a);
                        data[k+2]=c^(inc&a&b);
                        data[k+3]=d^(inc&a&b&c);
                    }
                    remaining&=~prefix;
                    if (one!=0) event(j*64+Long.numberOfTrailingZeros(one));
                }
            }
        }
        byte[] save() {
            var bytes=java.nio.ByteBuffer.allocate(data.length*8);
            bytes.asLongBuffer().put(data);
            return bytes.array();
        }
        void load(byte[] raw) {
            if (raw.length!=data.length*8) throw new IllegalArgumentException();
            java.nio.ByteBuffer.wrap(raw).asLongBuffer().get(data);
        }
    }

    static void require(boolean condition) {
        if (!condition) throw new AssertionError("step or observation mismatch");
    }

    static void audit(PrintWriter log) {
        for (boolean early:new boolean[]{false,true}) {
            Planes p=new Planes(64);
            p.premature=early;
            p.put(0,7);
            p.put(1,6);
            p.trace=new StringBuilder();
            p.run();
            require(p.trace.toString().startsWith(early?"B0/8/7/":"B0/8/6/"));
            log.printf("early=%s %s%n",early,p.trace);
        }
        long all=0,saved=0;
        for (int seed=0;seed<32;seed++) {
            var random=new SplittableRandom(129+seed);
            int n=192;
            var a=new Scalar(n);
            var b=new Planes(n);
            a.edit=b.edit=true;
            for (int i=0;i<n;i++) {
                int v=random.nextInt(9);
                a.put(i,v);
                b.put(i,v);
            }
            for (int t=0;t<512;t++) {
                for (int e=0;e<5;e++) {
                    int i=random.nextInt(n),op=random.nextInt(4);
                    a.change(i,op);
                    b.change(i,op);
                }
                a.tick=b.tick=t;
                a.trace=new StringBuilder();
                b.trace=new StringBuilder();
                a.run();
                b.run();
                require(a.trace.toString().equals(b.trace.toString()) && a.finished==b.finished);
                require(Arrays.equals(a.room,b.room) && Arrays.equals(a.occupied,b.occupied)
                        && Arrays.equals(a.power,b.power));
                if (t%13==0) {
                    byte[] bytes=b.save();
                    Arrays.fill(b.data,0L);
                    b.load(bytes);
                    saved++;
                }
                for (int i=0;i<n;i++) require(a.get(i)==b.get(i));
            }
            all+=a.events;
        }
        log.printf("ticks=16384 reads=3145728 events=%d checkpoints=%d%n",all,saved);
    }

    static State scene(String name,boolean planes) {
        State s=planes?new Planes(N):new Scalar(N);
        if (name.equals("closed")) Arrays.fill(s.room,0L);
        SplittableRandom r=new SplittableRandom(129);
        for (int i=0;i<N;i++) {
            int phase=switch(name) {
                case "mixed","closed" -> r.nextInt(8);
                case "scattered" -> i%512==0?1:0;
                default -> 0;
            };
            s.put(i,phase);
        }
        return s;
    }

    static void measure(PrintWriter stream,String name,boolean planes) {
        State s=scene(name,planes);
        String arm=planes?"C":"P";
        for (int t=0;t<512;t++) s.run();
        long[] wall=new long[1024];
        long before=s.finished;
        long t=cpu.getCurrentThreadCpuTime(),alloc=cpu.getCurrentThreadAllocatedBytes();
        for (int i=0;i<wall.length;i++) {
            long begin=System.nanoTime();
            s.run();
            wall[i]=System.nanoTime()-begin;
        }
        long used=cpu.getCurrentThreadAllocatedBytes()-alloc;
        long cpuNs=cpu.getCurrentThreadCpuTime()-t;
        long digest=1;
        for (int i=0;i<N;i++) digest=31*digest+s.get(i);
        require(s.finished-before==(name.equals("closed")?0:128L*N));
        long heap=Runtime.getRuntime().totalMemory()-Runtime.getRuntime().freeMemory();
        for (int i=0;i<wall.length;i++)
            stream.printf(Locale.ROOT,"%s,%s,%d,%d,%d,%d,%d,%d,%d,%d%n",name,arm,i,wall[i],cpuNs,
                used,heap,s.hash,digest,s.finished-before);
    }

    public static void main(String[] args) throws Exception {
        try (var out=new PrintWriter("trace.txt","UTF-8")) { audit(out); }
        try (var out=new PrintWriter("data.csv","UTF-8")) {
            out.println("scene,arm,tick,ns,cpu_ns,allocated,heap,events,state,output");
            int run=Integer.parseInt(args[0]);
            for (int i=0;i<CASES.length;i++) {
                String name=CASES[(i+run)%CASES.length];
                boolean first=((run+i/2)&1)!=0;
                measure(out,name,first);
                measure(out,name,!first);
            }
        }
    }
}
