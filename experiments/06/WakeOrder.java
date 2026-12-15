import com.sun.management.ThreadMXBean;
import dev.chronon.api.schedule.TickScheduler;
import java.lang.management.ManagementFactory;
import java.util.Random;

/** Minimal replay of a synchronized batch. No MC, inventories or signal listeners. */
public final class WakeOrder {
    private static final ThreadMXBean CPU=(ThreadMXBean)ManagementFactory.getThreadMXBean();
    private final TickScheduler clock;
    private final TickScheduler.Handle[] jobs;
    private int next;
    private boolean arm;

    WakeOrder(int n, TickScheduler.QueueMode mode) {
        clock=new TickScheduler(0,mode);
        jobs=new TickScheduler.Handle[n];
        for (int i=0;i<n;i++) {
            int id=i;
            jobs[i]=clock.register(t->{
                if (next++!=id) throw new AssertionError("wrong order at "+t);
                return arm?t+8:TickScheduler.SLEEP;
            });
        }
        drain();
    }

    private void drain() {
        next=0;
        if (clock.step()!=jobs.length || next!=jobs.length) throw new AssertionError("missing job");
    }

    private record Timings(long wake,long dispatch,long finish,long cpu,long allocated) {
        void print(int fork,int n,String order,int sample,String mode,int spill) {
            System.out.println(fork+","+n+","+order+","+sample+","+mode+","+spill+","
                    +wake+","+dispatch+","+finish+","+cpu+","+allocated);
        }
    }

    private Timings run(int[] order) {
        long bytes=CPU.getCurrentThreadAllocatedBytes(), cpu=CPU.getCurrentThreadCpuTime();
        arm=true;
        long t0=System.nanoTime();
        for (int i:order) jobs[i].wake();
        long t1=System.nanoTime();
        drain();
        long t2=System.nanoTime();
        arm=false;
        for (int i=1;i<8;i++) if (clock.step()!=0) throw new AssertionError("early job");
        long t3=System.nanoTime();
        drain();
        long t4=System.nanoTime();
        cpu=CPU.getCurrentThreadCpuTime()-cpu;
        bytes=CPU.getCurrentThreadAllocatedBytes()-bytes;
        if (clock.pendingCount()!=0) throw new AssertionError("backlog");
        return new Timings(t1-t0,t2-t1,t4-t3,cpu,bytes);
    }

    private static void test(int fork,int n,String kind) {
        int[] order=new int[n];
        var random=new Random(20261216);
        for(int i=0;i<n;i++) {
            int j=kind.equals("shuffle")?random.nextInt(i+1):i;
            order[i]=order[j];
            order[j]=kind.equals("reverse")?n-1-i:i;
        }
        // Count non-extreme keys independently of the scheduler.
        int lo=n,hi=-1,spill=0;
        for(int i:order) {
            if(i>lo && i<hi) spill++;
            lo=Math.min(i,lo);
            hi=Math.max(i,hi);
        }
        var heap=new WakeOrder(n,TickScheduler.QueueMode.HEAP);
        var bucket=new WakeOrder(n,TickScheduler.QueueMode.BUCKETS);
        for (int sample=-10;sample<24;sample++) {
            boolean heapFirst=((sample+fork)&1)==0;
            var a=(heapFirst?heap:bucket).run(order);
            var b=(heapFirst?bucket:heap).run(order);
            if(sample>=0) {
                (heapFirst?a:b).print(fork,n,kind,sample,"heap",n);
                (heapFirst?b:a).print(fork,n,kind,sample,"bucket",spill);
            }
        }
        heap.clock.close();
        bucket.clock.close();
    }

    public static void main(String[] args) {
        int fork=Integer.parseInt(args[0]);
        System.out.println("fork,n,order,sample,mode,heap_inserts,wake_ns,dispatch_ns,finish_ns,cpu_ns,allocated_B");
        String[] kinds={"sorted","reverse","shuffle"};
        for(int n:new int[]{1000,10000,100000})
            for(int i=0;i<3;i++) test(fork,n,kinds[(i+fork-1)%3]);
    }
}
