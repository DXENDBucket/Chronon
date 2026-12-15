import com.sun.management.ThreadMXBean;
import java.lang.management.ManagementFactory;
import java.util.Arrays;
import java.util.Locale;
import java.util.stream.Stream;

/** Balanced replay. The current accepted batch size is visible, future lengths are not. */
public final class Replay {
    static final ThreadMXBean BEAN=(ThreadMXBean) ManagementFactory.getThreadMXBean();
    static final long THREAD=Thread.currentThread().threadId();
    static final int N=100000, TICKS=512;
    static final Switching.Frame[] frames=Switching.inputs(N,10000);
    static final int[] lengths={1,2,4,8,16,32,64,128};

    static void replay(int fork, int length, boolean training) {
        long alloc=BEAN.getThreadAllocatedBytes(THREAD);
        Switching[] paths=Stream.of(Switching.Policy.values()).map(p -> new Switching(p,N,false))
                .toArray(Switching[]::new);
        System.err.printf(Locale.ROOT,"length=%d training=%s initBytes=%d heapUsed=%d%n",length,training,
                BEAN.getThreadAllocatedBytes(THREAD)-alloc,ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed());

        // Fill both near and far deadlines in a common prelude. Start adaptive paths in scan.
        for (int t=0;t<128;t++) for (var w:paths) w.step(frames[t],20,false);
        StringBuilder rows=new StringBuilder(320000);
        for (int t=0;t<TICKS;t++) {
            int k=(t/length)%2==0 ? 100 : 10000;
            Switching.Frame frame=frames[t%128];
            for (int pos=0;pos<paths.length;pos++) {
                int idx=(t+fork+(fork%2==0 ? pos : 5*pos))%6;
                Switching w=paths[idx];
                boolean was=w.event;
                long bytes=BEAN.getThreadAllocatedBytes(THREAD);
                long cpu=BEAN.getCurrentThreadCpuTime();
                long before=System.nanoTime();
                w.step(frame,k+20,k<=250);
                long ns=System.nanoTime()-before;
                cpu=BEAN.getCurrentThreadCpuTime()-cpu;
                bytes=BEAN.getThreadAllocatedBytes(THREAD)-bytes;
                if (w.completed!=12 || w.cancelled!=4 || w.calls!=k+32)
                    throw new AssertionError("work "+w.policy+" "+t);
                Check.queue(w,480,w.tick);
                if (!training) rows.append(fork).append(',').append(length).append(',').append(t)
                        .append(',').append(k).append(',').append(pos).append(',').append(w.policy)
                        .append(',').append(was?1:0).append(',').append(w.event?1:0).append(',').append(ns)
                        .append(',').append(w.migration).append(',').append(cpu).append(',').append(bytes)
                        .append(',').append(w.calls).append(',').append(w.completed).append(',').append(w.cancelled)
                        .append(',').append(w.maintenance).append(',').append(w.hash).append('\n');
            }
            for (var w:paths) if (w.hash!=paths[0].hash) throw new AssertionError("order");
        }
        for (var w:paths) {
            if (!Arrays.equals(w.due,paths[0].due) || !Arrays.equals(w.value,paths[0].value) ||
                    !Arrays.equals(w.input,paths[0].input)) throw new AssertionError("state");
            if (w.clock!=null) w.clock.close();
        }
        System.err.println("state="+Arrays.hashCode(paths[0].value)+" deadlines="+Arrays.hashCode(paths[0].due));
        if (!training) System.out.print(rows);
    }

    public static void main(String[] args) {
        if (!BEAN.isThreadCpuTimeEnabled() || !BEAN.isThreadAllocatedMemoryEnabled())
            throw new IllegalStateException("CPU/allocation counters required");
        int fork=Integer.parseInt(args[0]);
        System.out.println("fork,length,t,k,pos,path,was,event,ns,migration,cpu,alloc,calls,completed,cancelled,maintenance,hash");
        replay(fork,4,true);
        replay(fork,16,true);
        for (int i=0;i<lengths.length;i++) {
            int j=fork%2==0 ? i : lengths.length-1-i;
            replay(fork,lengths[(j+(fork/2)*3)%lengths.length],false);
        }
        if (System.out.checkError()) throw new AssertionError("output");
    }
}
