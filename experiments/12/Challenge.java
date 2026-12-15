import com.sun.management.ThreadMXBean;
import java.lang.management.ManagementFactory;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.Random;

/** Reuse the measured experiment-11 worlds, including all maintenance and cancellation work. */
public final class Challenge {
    static final ThreadMXBean BEAN=(ThreadMXBean)ManagementFactory.getThreadMXBean();
    static final long THREAD=Thread.currentThread().threadId();
    static final int N=100000, TICKS=512;
    static final String[] NAMES={"SCAN","BITMAP","EAGER","WAIT14","MIX","MIRROR"};
    static final Switching.Frame[] FRAMES=Switching.inputs(N,10000);
    static final int[] CDF=new int[257];

    static final class Controller {
        final int index;
        final Switching world;
        final Random rng;
        int streak, threshold;
        Controller(int index,int seed,boolean check) {
            this.index=index;
            rng=new Random(seed);
            world=new Switching(switch (index) {
                case 0 -> Switching.Policy.SCAN;
                case 1 -> Switching.Policy.BITMAP;
                case 5 -> Switching.Policy.MIRROR;
                default -> Switching.Policy.EAGER;
            },N,check);
        }
        void step(Switching.Frame f,int k) {
            boolean sparse=k<=250;
            if (index==3 || index==4) {
                if (!sparse) streak=0;
                else if (++streak==1) {
                    threshold=index==3 ? 14 : 1+upperBound(rng.nextInt(1_000_000_000));
                }
                sparse=streak>=threshold && streak>0;
            }
            world.step(f,k+20,sparse);
        }
        static int upperBound(int ticket) {
            int lo=0,hi=CDF.length;
            while (lo<hi) {
                int mid=(lo+hi)>>>1;
                if (CDF[mid]<=ticket) lo=mid+1;
                else hi=mid;
            }
            return lo;
        }
    }

    static void run(int fork,int rep,int scene,String word) {
        boolean check=rep<0;
        long initial=BEAN.getThreadAllocatedBytes(THREAD);
        Controller[] paths=new Controller[6];
        for (int i=0;i<6;i++) paths[i]=new Controller(i,20261218+fork*1000+rep*100+scene,check);
        System.err.printf("scene=%d rep=%d initBytes=%d heapUsed=%d%n",scene,rep,
                BEAN.getThreadAllocatedBytes(THREAD)-initial,ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed());
        for (int tick=0;tick<128;tick++) for (var c:paths) c.world.step(FRAMES[tick],20,false);
        StringBuilder out=new StringBuilder(350000);
        for (int tick=0;tick<TICKS;tick++) {
            var f=FRAMES[tick%128];
            int k=word.charAt(tick)=='S' ? 100 : 10000;
            for (int pos=0;pos<6;pos++) {
                int idx=(tick+fork+3*(rep+2)+(fork%2==0 ? pos : 5*pos))%6;
                Controller c=paths[idx];
                Switching w=c.world;
                boolean old=w.event;
                long alloc=BEAN.getThreadAllocatedBytes(THREAD);
                long cpu=BEAN.getCurrentThreadCpuTime();
                long start=System.nanoTime();
                c.step(f,k);
                long ns=System.nanoTime()-start;
                cpu=BEAN.getCurrentThreadCpuTime()-cpu;
                alloc=BEAN.getThreadAllocatedBytes(THREAD)-alloc;
                Check.queue(w,480,w.tick);
                if (w.completed!=12 || w.cancelled!=4 || w.calls!=k+32) throw new AssertionError("work");
                if (!check) out.append(fork).append(',').append(rep).append(',').append(scene).append(',')
                        .append(tick).append(',').append(k).append(',').append(pos).append(',').append(NAMES[idx])
                        .append(',').append(c.threshold).append(',').append(old?1:0).append(',').append(w.event?1:0)
                        .append(',').append(ns).append(',').append(w.migration).append(',').append(cpu).append(',').append(alloc)
                        .append(',').append(w.calls).append(',').append(w.completed).append(',').append(w.cancelled)
                        .append(',').append(w.maintenance).append(',').append(w.hash).append('\n');
            }
            var ref=paths[0].world;
            for (var c:paths) {
                var w=c.world;
                if (w.hash!=ref.hash) throw new AssertionError("order");
                if (check && (!Arrays.equals(ref.trace,0,w.calls,w.trace,0,w.calls) ||
                        !Arrays.equals(ref.due,w.due) || !Arrays.equals(ref.value,w.value)))
                    throw new AssertionError("tick state or order");
            }
        }
        var ref=paths[0].world;
        for (var c:paths) {
            var w=c.world;
            if (!Arrays.equals(ref.due,w.due) || !Arrays.equals(ref.value,w.value) || !Arrays.equals(ref.input,w.input))
                throw new AssertionError("final state");
            if (w.clock!=null) w.clock.close();
        }
        System.err.printf("state=%d due=%d%n",Arrays.hashCode(ref.value),Arrays.hashCode(ref.due));
        if (!check) System.out.print(out);
    }

    public static void main(String[] args) throws Exception {
        if (!BEAN.isThreadCpuTimeEnabled() || !BEAN.isThreadAllocatedMemoryEnabled()) throw new IllegalStateException();
        int fork=Integer.parseInt(args[0]);
        var lines=Files.readAllLines(Path.of(args[1]));
        var probs=lines.remove(0).split(",");
        for (int i=0;i<CDF.length;i++) CDF[i]=Integer.parseInt(probs[i])+(i==0?0:CDF[i-1]);
        if (CDF[256]!=1_000_000_000) throw new AssertionError();
        System.out.println("fork,rep,scene,t,k,pos,path,threshold,was,event,ns,migration,cpu,alloc,calls,completed,cancelled,maintenance,hash");
        run(fork,-2,6,lines.get(6));
        run(fork,-1,3,lines.get(3));
        for (int rep=0;rep<2;rep++) for (int j=0;j<lines.size();j++) {
            int scene=Math.floorMod(3*fork+((fork+rep)%2==0 ? j : -1-j),lines.size());
            run(fork,rep,scene,lines.get(scene));
        }
        if (System.out.checkError()) throw new AssertionError("output");
    }
}
