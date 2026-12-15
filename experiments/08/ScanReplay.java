package example.press;

import com.sun.management.ThreadMXBean;
import dev.chronon.api.schedule.TickScheduler;
import dev.chronon.api.schedule.TickScheduler.QueueMode;
import java.lang.management.ManagementFactory;
import java.util.*;

import static dev.chronon.api.schedule.TickScheduler.SLEEP;

/** Temporary scheduler overlay only. Reuses the alpha.4 press implementation. */
public final class ScanReplay {
    static final int N=100_000;
    static final int[] RATES={100,250,500,750,1000,1250,1500,2000,3000,4000,6000,10000,25000,50000,N};
    static final String[] ORDERS={"bsa","bas","sba","sab","abs","asb"};
    static final ThreadMXBean CPU=(ThreadMXBean)ManagementFactory.getThreadMXBean();
    static final int[] ids=new int[N];
    static final long[] output=new long[N];
    final TickScheduler clock;
    final TimedPress[] presses=new TimedPress[N];

    ScanReplay(QueueMode mode) {
        clock=new TickScheduler(0,mode);
        Arrays.setAll(presses,i->new TimedPress(clock));
        check(clock.flush()==N);
    }

    static void check(boolean ok) {
        if (!ok) throw new AssertionError();
    }

    // Switch twice with pending timers, cancellation and wake during dispatch.
    static void semantics(QueueMode mode) {
        try (var clock=new TickScheduler(0,mode)) {
            var calls=new ArrayList<Integer>();
            var handles=new TickScheduler.Handle[8];
            for (int i=0;i<handles.length;i++) {
                int id=i;
                handles[i]=clock.register(t->{
                    calls.add(id);
                    if (t==0) return id==5 ? 2 : id==4 ? 3 : SLEEP;
                    if (id==0) {
                        handles[2].close();
                        handles[6].wake();
                        handles[6].wake();
                    }
                    return SLEEP;
                });
            }
            check(clock.step()==8 && clock.pendingCount()==2);
            calls.clear();
            handles[1].wake();
            check(clock.step()==1 && clock.scanned()==(mode==QueueMode.SCAN));
            for (int id:new int[]{0,7,2,1,3,4}) handles[id].wake();
            check(clock.flush()==7 && clock.scanned()==(mode!=QueueMode.BITMAP));
            check(clock.pendingCount()==0);
            handles[1].wake();
            check(clock.step()==1 && clock.scanned()==(mode==QueueMode.SCAN));
            check(clock.step()==0 && calls.equals(List.of(1,0,1,3,4,5,6,7,1)));
        }
    }

    record Sample(long wake,long dispatch,long finish,long cpu,long bytes,int marked,
                  boolean scanned,boolean finishScan) {}

    Sample run(int n) {
        long tick=clock.now();
        long bytes=CPU.getCurrentThreadAllocatedBytes(), cpu=CPU.getCurrentThreadCpuTime();
        long a=System.nanoTime();
        for (int i=0;i<n;i++) presses[ids[i]].insert();
        long b=System.nanoTime();
        int marked=clock.markedCount();
        int started=clock.step();
        long c=System.nanoTime();
        boolean scan=clock.scanned();
        check(started==n && clock.pendingCount()==n && clock.nextDeadline()==tick+8);
        for (int k=1;k<8;k++) check(clock.step()==0);
        long d=System.nanoTime();
        int finished=clock.step();
        long e=System.nanoTime();
        boolean finishScan=clock.scanned();
        check(finished==n && clock.pendingCount()==0 && clock.nextDeadline()==SLEEP);
        for (int k=9;k<32;k++) check(clock.step()==0);
        cpu=CPU.getCurrentThreadCpuTime()-cpu;
        bytes=CPU.getCurrentThreadAllocatedBytes()-bytes;
        return new Sample(b-a,c-b,e-d,cpu,bytes,marked,scan,finishScan);
    }

    public static void main(String[] args) {
        int fork=Integer.parseInt(args[0]);
        var rng=new Random(20261216);
        for (int i=0;i<N;i++) {
            int j=rng.nextInt(i+1);
            ids[i]=ids[j];
            ids[j]=i;
        }
        var modes=new QueueMode[]{QueueMode.BITMAP,QueueMode.SCAN,QueueMode.AUTO};
        for (var mode:modes) semantics(mode);
        var sims=Arrays.stream(modes).map(ScanReplay::new).toArray(ScanReplay[]::new);
        System.out.println("fork,n,sample,order,mode,wake_ns,dispatch_ns,finish_ns,cpu_ns,allocated_B,marked,scan,finish_scan");
        // Interleave densities so the same clock repeatedly changes route.
        for (int sample=-6;sample<12;sample++) {
            for (int k=0;k<RATES.length;k++) {
                int n=RATES[(k*7+fork+sample+6)%RATES.length];
                String order=ORDERS[(sample+6+fork)%6];
                for (int j=0;j<3;j++) {
                    int m="bsa".indexOf(order.charAt(j));
                    var r=sims[m].run(n);
                    if (sample>=0)
                        System.out.println(fork+","+n+","+sample+","+order+","+modes[m]+","+r.wake+","+r.dispatch+","
                                +r.finish+","+r.cpu+","+r.bytes+","+r.marked+","+r.scanned+","+r.finishScan);
                }
                for (int i=0;i<n;i++) output[ids[i]]++;
                for (var sim:sims) {
                    for (int i=0;i<N;i++)
                        if (!sim.presses[i].matches(sim.clock.now()-1,0,output[i],8,true))
                            throw new AssertionError("press "+i+" tick "+sim.clock.now());
                }
            }
        }
        for (var sim:sims) sim.clock.close();
    }
}
