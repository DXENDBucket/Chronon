import com.sun.management.ThreadMXBean;
import dev.chronon.api.schedule.TickScheduler;
import java.io.PrintWriter;
import java.lang.management.ManagementFactory;
import java.util.Arrays;
import java.util.Random;

import static dev.chronon.api.schedule.TickScheduler.SLEEP;

/** Standalone, single-threaded replay against the distributed library. */
public final class Matrix {
    static final int[] SIZES = {16,64,256,1000,4000,16000,64000,100000,1000000};
    static final int[] RATES = {0,1,10,100,1000,5000,10000};
    static final String[] ORDERS = {"012","120","201","210","102","021"};
    static final ThreadMXBean BEAN = (ThreadMXBean)ManagementFactory.getThreadMXBean();
    static final PrintWriter OUT = new PrintWriter(System.out);
    static final long THREAD = Thread.currentThread().threadId();
    static final long START = System.nanoTime();
    enum Phase { CHANGE, TIMER, BURST, CHURN }

    static final class World {
        final TickScheduler clock;
        final TickScheduler.Signal[] signals;
        final TickScheduler.Handle[] handles;
        final TickScheduler.SignalBatch batch;
        final long[] state;
        final boolean[] active;
        int work;
        long calls, hash;
        boolean repeat;

        World(int n, TickScheduler.QueueMode mode) {
            state = new long[n];
            active = new boolean[n];
            if (mode == null) {
                clock = null;
                signals = null;
                handles = null;
                batch = null;
                return;
            }
            clock = new TickScheduler(0, mode);
            signals = new TickScheduler.Signal[n];
            handles = new TickScheduler.Handle[n];
            for (int i=0;i<n;i++) {
                signals[i] = clock.signal();
                bind(i);
            }
            batch = clock.signalBatch(signals);
            if (clock.flush()!=n) throw new AssertionError();
        }

        void bind(int id) {
            handles[id] = clock.register(now -> {
                if (!active[id]) return SLEEP; // initial evaluation on registration
                apply(id);
                return repeat ? now+1 : SLEEP;
            }, signals[id]);
        }

        void apply(int id) {
            long x = state[id] + 1;
            if (work != 0) {
                // Synthetic progress and output counters packed into one word.
                x = (x & 255) >= 80 ? (x & ~255L) + 256 : x;
                if (work == 2) {
                    for (int r=0;r<24;r++) x = Long.rotateLeft(x * 0x9e3779b97f4a7c15L + id, 17);
                }
            }
            state[id] = x;
            active[id] = repeat;
            calls++;
            hash = 31*hash + id;
        }

        void reload() {
            // Persistent state slots and signal IDs survive re-binding the last 1%.
            if (clock == null) return;
            int start = state.length - (state.length+99)/100;
            for (int i=start;i<state.length;i++) handles[i].close();
            for (int i=start;i<state.length;i++) bind(i);
            if (clock.flush()!=state.length-start) throw new AssertionError();
        }

        void tick(int[] ids, int k) {
            for (int j=0;j<k;j++) active[ids[j]] = true;
            if (clock == null) {
                for (int i=0;i<active.length;i++) if (active[i]) apply(i);
            } else {
                if (k>0) batch.changed(ids,0,k);
                clock.step();
            }
        }

        void check(int pending) {
            if (clock != null && (clock.registeredCount()!=state.length ||
                    clock.pendingCount()!=pending || clock.nextDeadline()!=(pending==0 ? SLEEP : clock.now())))
                throw new AssertionError("deadline or count");
        }
    }

    static int[] layout(int n, int kind) {
        int width = kind==2 ? Math.min(64,n/4) : 1;
        int[] groups = new int[(n+width-1)/width];
        Random random = new Random(20261216L+n);
        for (int i=0;i<groups.length;i++) {
            int j = kind==0 ? i : random.nextInt(i+1);
            groups[i] = groups[j];
            groups[j] = i;
        }
        int[] ids = new int[n];
        int p=0;
        for (int g : groups)
            for (int i=g*width;i<Math.min(n,(g+1)*width);i++) ids[p++]=i;
        return ids;
    }

    static void block(World[] worlds, String order, String prefix, int[] ids,
                      int k, Phase phase, boolean idle, int repetitions) {
        int changes = idle || phase==Phase.TIMER ? 0 : k;
        int due = idle ? 0 : k;
        for (int pos=0;pos<3;pos++) {
            int index = order.charAt(pos)-'0';
            World w = worlds[index];
            w.hash=1;
            w.calls=0;
            long alloc = BEAN.getThreadAllocatedBytes(THREAD);
            long cpu = BEAN.getCurrentThreadCpuTime();
            long start = System.nanoTime();
            for (int i=0;i<repetitions;i++) {
                if (phase==Phase.CHURN) w.reload();
                w.tick(ids,changes);
            }
            long elapsed = System.nanoTime()-start;
            cpu = BEAN.getCurrentThreadCpuTime()-cpu;
            alloc = BEAN.getThreadAllocatedBytes(THREAD)-alloc;
            w.check(w.repeat ? k : 0);
            if (w.calls!=(long)due*repetitions) throw new AssertionError("callback count");
            if (prefix!=null) OUT.println(prefix+","+(idle?1:0)+","+repetitions+","+pos+","+index+","
                    +elapsed+","+cpu+","+alloc+","+w.calls+","+w.hash);
        }
        for (World w:worlds) if (w.hash!=worlds[0].hash) throw new AssertionError("registration order");
    }

    static void run(int n,int fork,boolean warm) {
        long initial=BEAN.getThreadAllocatedBytes(THREAD);
        World[] worlds = {new World(n,null),new World(n,TickScheduler.QueueMode.BUCKETS),
                new World(n,TickScheduler.QueueMode.BITMAP)};
        System.err.printf("n=%d initBytes=%d heapUsed=%d%n",n,
                BEAN.getThreadAllocatedBytes(THREAD)-initial,ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed());
        int samples = warm ? 0 : n<=1000 ? 24 : n<=16000 ? 12 : n<=100000 ? 6 : 2;
        int reps = Math.max(1,1024/n);
        int[][] inputs = {layout(n,0),layout(n,1),layout(n,2)};
        for (Phase phase:Phase.values()) for (int work=0;work<3;work++)
            for (int layout=0;layout<3;layout++) for (int bp:RATES) {
                int k=(int)(((long)n*bp+5000)/10000);
                int[] ids = inputs[layout];
                for (World w:worlds) {
                    w.work=work;
                    if (phase==Phase.TIMER) {
                        w.repeat=true;
                        w.tick(ids,k);
                        w.check(k);
                    }
                }
                for (int s=n>100000 ? -1 : -3;s<samples;s++) {
                    String order=ORDERS[Math.floorMod(2*fork+s,6)];
                    String row=s<0 ? null : fork+","+n+","+bp+","+k+","+layout+","+work+","+phase+","+s;
                    block(worlds,order,row,ids,k,phase,false,phase==Phase.BURST ? 1 : reps);
                    if (phase==Phase.BURST) block(worlds,order,row,ids,k,phase,true,7);
                }
                for (World w:worlds) {
                    if (w.repeat) {
                        w.repeat=false;
                        w.tick(ids,0);
                    }
                    w.check(0);
                    if (!Arrays.equals(worlds[0].state,w.state) || !Arrays.equals(worlds[0].active,w.active))
                        throw new AssertionError("state mismatch");
                }
            }
        for (World w:worlds) if (w.clock!=null) w.clock.close();
        OUT.flush();
        if (OUT.checkError()) throw new AssertionError("output");
        System.err.printf("fork %d, N=%d, elapsed %.1fs%n",fork,n,(System.nanoTime()-START)/1e9);
    }

    public static void main(String[] args) {
        int fork=Integer.parseInt(args[0]);
        if (!BEAN.isThreadCpuTimeEnabled() || !BEAN.isThreadAllocatedMemoryEnabled())
            throw new IllegalStateException("CPU/allocation counters required");
        OUT.println("fork,n,bp,k,layout,work,phase,sample,idle,ticks,pos,path,ns,cpu,alloc,calls,hash");
        run(4000,fork,true);
        for (int i=0;i<SIZES.length;i++) {
            int j=fork==0 ? i : fork==1 ? SIZES.length-1-i : (4*i+2)%SIZES.length;
            run(SIZES[j],fork,false);
        }
    }
}
