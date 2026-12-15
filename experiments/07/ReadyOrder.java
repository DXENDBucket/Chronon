import com.sun.management.ThreadMXBean;
import dev.chronon.api.schedule.TickScheduler;
import java.lang.management.ManagementFactory;
import java.util.Random;

/** Replay identical wake orders on both backends. Validate every callback. */
public final class ReadyOrder {
    private static final ThreadMXBean CPU=(ThreadMXBean)ManagementFactory.getThreadMXBean();
    private final TickScheduler clock;
    private final TickScheduler.Handle[] jobs;
    private final int stride, replace;
    private int base, next, step;
    private boolean arm;

    ReadyOrder(int n, int stride, int replace, TickScheduler.QueueMode mode) {
        clock=new TickScheduler(0,mode);
        this.stride=stride;
        this.replace=replace;
        jobs=new TickScheduler.Handle[n];
        for (int i=0;i<n;i++) register(i);
        drain(0,1,n);
    }

    private void register(int id) {
        jobs[id%jobs.length]=clock.register(t->{
            if (next!=id) throw new AssertionError("expected "+next+" got "+id+" at "+t);
            next+=step;
            return arm?t+8:TickScheduler.SLEEP;
        });
    }

    private void drain(int first,int gap,int count) {
        next=first;
        step=gap;
        if (clock.step()!=count || next!=first+gap*count) throw new AssertionError("missing job");
    }

    private record Times(long churn,long wake,long dispatch,long finish,long cpu,long bytes) {
        void print(int fork,int n,String order,int sample,String mode,int middle) {
            System.out.println(fork+","+n+","+order+","+sample+","+mode+","+middle+","
                    +churn+","+wake+","+dispatch+","+finish+","+cpu+","+bytes);
        }
    }

    private Times run(int[] order) {
        long bytes=CPU.getCurrentThreadAllocatedBytes(), cpu=CPU.getCurrentThreadCpuTime();
        long t0=System.nanoTime();
        if (replace>0) {
            for (int i=0;i<replace;i++) {
                jobs[(base+i)%jobs.length].close();
                register(base+jobs.length+i);
            }
            drain(base+jobs.length,1,replace);
            base+=replace;
        }
        arm=true;
        long t1=System.nanoTime();
        for (int i:order) jobs[(base+i*stride)%jobs.length].wake();
        long t2=System.nanoTime();
        drain(base,stride,order.length);
        long t3=System.nanoTime();
        arm=false;
        for (int i=1;i<8;i++) if (clock.step()!=0) throw new AssertionError("early job");
        long t4=System.nanoTime();
        drain(base,stride,order.length);
        long t5=System.nanoTime();
        cpu=CPU.getCurrentThreadCpuTime()-cpu;
        bytes=CPU.getCurrentThreadAllocatedBytes()-bytes;
        if (clock.pendingCount()!=0 || clock.registeredCount()!=jobs.length)
            throw new AssertionError("backlog or leak");
        return new Times(replace>0?t1-t0:0,t2-t1,t3-t2,t5-t4,cpu,bytes);
    }

    private static void test(int fork,int n,String kind) {
        int stride=kind.equals("sparse")?1000:1;
        int replace=kind.equals("churn")?1000:0;
        int[] order=new int[n/stride];
        var random=new Random(20261216);
        for(int i=0;i<order.length;i++) {
            int j=switch(kind) {
                case "sorted","reverse" -> i;
                default -> random.nextInt(i+1);
            };
            order[i]=order[j];
            order[j]=kind.equals("reverse")?n-1-i:i;
        }
        int lo=n,hi=-1,middle=0;
        for(int i:order) {
            if(i>lo && i<hi) middle++;
            lo=Math.min(i,lo);
            hi=Math.max(i,hi);
        }
        var bucket=new ReadyOrder(n,stride,replace,TickScheduler.QueueMode.BUCKETS);
        var bitmap=new ReadyOrder(n,stride,replace,TickScheduler.QueueMode.BITMAP);
        // With 100k live entries and 1k replacements per batch the first
        // growth occurs in sample 21 and the first in-place rebuild in 183.
        int samples=replace==0?24:200;
        for (int sample=-10;sample<samples;sample++) {
            boolean first=((sample+fork)&1)==0;
            var a=(first?bucket:bitmap).run(order);
            var b=(first?bitmap:bucket).run(order);
            if(sample>=0) {
                (first?a:b).print(fork,n,kind,sample,"bucket",middle);
                (first?b:a).print(fork,n,kind,sample,"bitmap",middle);
            }
        }
        bucket.clock.close();
        bitmap.clock.close();
    }

    public static void main(String[] args) {
        int fork=Integer.parseInt(args[0]);
        System.out.println("fork,n,order,sample,mode,middle,churn_ns,wake_ns,dispatch_ns,finish_ns,cpu_ns,allocated_B");
        String[] kinds={"sorted","reverse","shuffle"};
        for(int n:new int[]{1000,10000,100000})
            for(int i=0;i<3;i++) test(fork,n,kinds[(i+fork-1)%3]);
        test(fork,100000,"sparse");
        test(fork,100000,"churn");
    }
}
