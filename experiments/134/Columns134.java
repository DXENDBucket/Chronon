package research;

import java.io.*;
import java.lang.management.ManagementFactory;
import java.util.*;
import com.sun.management.ThreadMXBean;

/** A split before an observed commit is mandatory even for a read-only subscription. */
public final class Columns134 {
    static final long LOW=0x0101010101010101L;
    static final int N=61440;
    static final String[] CASES={"sync0","sync1","sync8","sync64","mixed0","mixed1","mixed8","mixed64"};
    static final ThreadMXBean cpu=(ThreadMXBean)ManagementFactory.getThreadMXBean();

    static void check(boolean ok) { if (!ok) throw new AssertionError("trace or lane"); }
    static long one(int i) { return 1L<<(8*i); }
    static int at(long v,int i) { return (int)(v>>>(8*i)&255); }

    abstract static class Table {
        final int groups;
        final long[] power,watch;
        long made,attempts,hash=1;
        boolean cancel;
        StringBuilder trace;

        Table(int n) {
            groups=n/8;
            power=new long[groups];
            watch=new long[groups];
        }
        abstract void set(int j,long a,long b,long p);
        abstract long get(int j,int column);
        abstract void step(int tick);

        // A subscription can inspect the just-committed predecessor and still-unvisited successor.
        boolean before(int index,int previousOutput,int nextProgress,int tick) {
            attempts++;
            hash=hash*31+(index*65536L+previousOutput*256+nextProgress);
            if (trace!=null) trace.append('B').append(index).append('/').append(previousOutput)
                    .append('/').append(nextProgress).append(';');
            return cancel && ((index*5+tick+previousOutput+nextProgress)&3)==0;
        }
        void reset(boolean mixed,int per64) {
            var random=new SplittableRandom(134);
            for (int j=0;j<groups;j++) {
                long w=0,s=0;
                for (int i=0;i<8;i++) {
                    if (mixed) w|=one(i)*random.nextInt(8);
                    int id=8*j+i;
                    if (per64!=0 && id%(64/per64)==((id/64)%(64/per64))) s|=one(i);
                }
                set(j,LOW*64,0,w);
                power[j]=LOW;
                watch[j]=s;
            }
        }
        // The loading boundary is outside the timed loop, after the previous batch is audited.
        void refill() {
            for (int j=0;j<groups;j++) {
                check(get(j,0)==32*LOW && get(j,1)==32*LOW);
                set(j,LOW*64,0,get(j,2));
            }
        }
        long digest() {
            long h=hash;
            for (int j=0;j<groups;j++) for (int c=0;c<3;c++) h=h*31+get(j,c);
            return h;
        }
    }

    static final class ByteTable extends Table {
        private final byte[][] cells;
        ByteTable(int n) { super(n); cells=new byte[3][n]; }
        void set(int j,long a,long b,long p) {
            for (int i=0;i<8;i++) {
                int k=8*j+i;
                cells[0][k]=(byte)at(a,i);
                cells[1][k]=(byte)at(b,i);
                cells[2][k]=(byte)at(p,i);
            }
        }
        long get(int j,int col) {
            long v=0;
            for (int i=0;i<8;i++) v+=one(i)*cells[col][8*j+i];
            return v;
        }
        void step(int tick) {
            byte[] a=cells[0],b=cells[1],p=cells[2];
            for (int j=0;j<groups;j++) {
                int s=j*8;
                long enabled=power[j],seen=watch[j];
                for (int i=0;i<8;i++) {
                    int k=s+i;
                    if (a[k]==0 || (enabled&one(i))==0) continue;
                    if (p[k]<8) p[k]++;
                    if (p[k]!=8 || b[k]==64) continue;
                    if ((seen&one(i))!=0 && before(k,b[s+((i+7)&7)],p[s+((i+1)&7)],tick)) continue;
                    a[k]--;
                    b[k]++;
                    p[k]=0;
                    made++;
                }
            }
        }
    }

    static final class WordTable extends Table {
        private final long[][] words;
        WordTable(int n) { super(n); words=new long[3][groups]; }
        void set(int j,long a,long b,long p) { words[0][j]=a; words[1][j]=b; words[2][j]=p; }
        long get(int j,int col) { return words[col][j]; }

        void step(int tick) {
            for (int j=0;j<groups;j++) {
                long a=words[0][j],b=words[1][j],p=words[2][j];
                long on=power[j]&((a+127*LOW)>>>7);
                long due=on&~(b>>>6)&((p+LOW)>>>3);
                long inc=on&~(p>>>3);
                if (due==0) { words[2][j]=p+inc; continue; }
                long observed=due&watch[j];
                // Before sees the current lane at 8 and all preceding inventory commits.
                while (observed!=0) {
                    long bit=Long.lowestOneBit(observed);
                    int i=Long.numberOfTrailingZeros(bit)/8;
                    long earlier=due&(bit-1);
                    p=(p+(inc&(bit|(bit-1))))&~(earlier*255);
                    a-=earlier;
                    b+=earlier;
                    made+=Long.bitCount(earlier);
                    if (!before(8*j+i,at(b,i+7),at(p,i+1),tick)) {
                        a-=bit;
                        b+=bit;
                        p&=~(bit*255);
                        made++;
                    }
                    long later=~(bit|(bit-1));
                    due&=later;
                    inc&=later;
                    observed&=observed-1;
                }
                set(j,a-due,b+due,(p+inc)&~(due*255));
                made+=Long.bitCount(due);
            }
        }
    }

    static void audit(PrintWriter log) {
        var r=new SplittableRandom(134);
        ByteTable a=new ByteTable(64);
        WordTable b=new WordTable(64);
        a.cancel=b.cancel=true;
        long canceled=0;
        for (int t=0;t<8192;t++) {
            for (int j=0;j<8;j++) {
                if (t%16==0) {
                    long x=0,y=0,w=0;
                    for (int i=0;i<8;i++) {
                        int count=r.nextInt(5);
                        x+=one(i)*count;
                        y+=one(i)*(64-r.nextInt(6));
                        if (count>0) w+=one(i)*r.nextInt(9);
                    }
                    a.set(j,x,y,w);
                    b.set(j,x,y,w);
                }
                a.power[j]=b.power[j]=r.nextLong()&LOW;
                a.watch[j]=b.watch[j]=r.nextLong()&LOW;
            }
            a.trace=new StringBuilder();
            b.trace=new StringBuilder();
            a.step(t);
            b.step(t);
            check(a.trace.toString().equals(b.trace.toString()) && a.made==b.made && a.hash==b.hash);
            for (int j=0;j<8;j++) for (int col=0;col<3;col++) check(a.get(j,col)==b.get(j,col));
            // Count cancellations through the reference predicate's inputs independently of the word path.
            for (String event:a.trace.toString().split(";")) if (!event.isEmpty()) {
                String[] q=event.substring(1).split("/");
                if (((Integer.parseInt(q[0])*5+t+Integer.parseInt(q[1])+Integer.parseInt(q[2]))&3)==0) canceled++;
            }
        }
        check(canceled>0);
        log.println("lanes=524288 events="+a.attempts+" canceled="+canceled+" made="+a.made);
        // First two lanes ready, third still at 6. If delivery 0 is deferred or 2 advanced,
        // the observer at 1 can distinguish the worlds at once.
        WordTable witness=new WordTable(8);
        witness.set(0,LOW,0,0x60707);
        witness.power[0]=LOW;
        witness.watch[0]=one(1);
        witness.trace=new StringBuilder();
        witness.step(0);
        check("B1/1/6;".contentEquals(witness.trace));
        log.println("visible="+witness.trace);
    }

    static void measure(PrintWriter out,String name,boolean packed) {
        boolean mixed=name.startsWith("mixed");
        int density=Integer.parseInt(name.substring(mixed?5:4));
        Table s=packed?new WordTable(N):new ByteTable(N);
        s.reset(mixed,density);
        long[] times=new long[1024];
        long thread=0,bytes=0;
        for (int part=-2;part<4;part++) {
            long before=s.made,seen=s.attempts;
            long alloc=cpu.getCurrentThreadAllocatedBytes(),start=cpu.getCurrentThreadCpuTime();
            for (int t=0;t<256;t++) {
                long begin=System.nanoTime();
                s.step(t);
                long cost=System.nanoTime()-begin;
                if (part>=0) times[part*256+t]=cost;
            }
            if (part>=0) {
                thread+=cpu.getCurrentThreadCpuTime()-start;
                bytes+=cpu.getCurrentThreadAllocatedBytes()-alloc;
            }
            check(s.made-before==32L*N && s.attempts-seen==32L*N*density/64);
            s.refill();
        }
        long digest=s.digest();
        long heap=Runtime.getRuntime().totalMemory()-Runtime.getRuntime().freeMemory();
        for (int i=0;i<times.length;i++)
            out.println(name+","+(packed?"C":"P")+","+i+","+times[i]+","+thread+","+bytes+","+
                        heap+","+digest+","+s.made+","+s.attempts);
    }

    public static void main(String[] args) throws Exception {
        try (var log=new PrintWriter("trace.txt","UTF-8")) { audit(log); }
        int id=Integer.parseInt(args[0]);
        try (var out=new PrintWriter("series.csv","UTF-8")) {
            out.println("scene,arm,tick,ns,cpu,bytes,heap,digest,total,events");
            for (int j=0;j<CASES.length;j++) {
                String name=CASES[(j+id*3)%CASES.length];
                boolean first=((id+((j+id*3)%CASES.length))&1)==1;
                measure(out,name,first);
                measure(out,name,!first);
            }
        }
    }
}
