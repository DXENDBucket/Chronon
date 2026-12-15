package research.deadlines;

import com.sun.management.ThreadMXBean;
import java.io.*;
import java.lang.management.ManagementFactory;
import java.nio.file.*;
import java.util.*;
import net.minecraft.server.MinecraftServer;
import net.neoforged.fml.common.Mod;

@Mod("chronon_deadline_lab")
public final class Server13 {
    static final int FORK=Integer.getInteger("chronon.deadlines",-1);
    static final ThreadMXBean BEAN=(ThreadMXBean)ManagementFactory.getThreadMXBean();
    static final Runtime RT=Runtime.getRuntime();
    static int age,row,block,queue,finished;
    static int[][] plan;
    static DeadlineRun run;
    static long[][] rows;
    static long cpu,alloc,begin,logic,initBytes;
    static boolean active;

    public static void start(MinecraftServer server) {
        if (FORK<0 || ++age<60 || finished!=0) return;
        if (age==60) {
            if (!BEAN.isThreadCpuTimeEnabled() || !BEAN.isThreadAllocatedMemoryEnabled()) throw new AssertionError();
            try {
                long before=BEAN.getCurrentThreadAllocatedBytes();
                run=new DeadlineRun(false);
                initBytes=BEAN.getCurrentThreadAllocatedBytes()-before;
                plan=Files.readAllLines(Path.of("plan.txt")).stream()
                        .map(line -> Arrays.stream(line.split(",")).mapToInt(Integer::parseInt).toArray()).toArray(int[][]::new);
            } catch (IOException e) { throw new UncheckedIOException(e); }
            rows=new long[plan.length*DeadlineRun.LENGTH][20];
            server.tickRateManager().requestGameToSprint(rows.length+100);
        }
        if (row%DeadlineRun.LENGTH==0) {
            int[] c=plan[block];
            run.begin(c[0],c[1],c[2]);
        }
        Switching.Frame f=run.prepare();
        queue=server.getPendingTasksCount();
        active=true;
        alloc=BEAN.getCurrentThreadAllocatedBytes();
        cpu=BEAN.getCurrentThreadCpuTime();
        begin=System.nanoTime();
        run.apply(f);
        logic=System.nanoTime()-begin;
    }

    public static void finish(MinecraftServer server) {
        if (!active) return;
        long wall=System.nanoTime()-begin;
        long usedCpu=BEAN.getCurrentThreadCpuTime()-cpu;
        long bytes=BEAN.getCurrentThreadAllocatedBytes()-alloc;
        active=false;
        Switching w=run.w;
        long[] a=rows[row++];
        a[0]=block; a[1]=run.step; a[2]=server.getTickCount();
        a[3]=logic; a[4]=wall; a[5]=usedCpu; a[6]=bytes; a[7]=RT.totalMemory()-RT.freeMemory();
        a[8]=queue; a[9]=server.getPendingTasksCount(); a[10]=w.calls; a[11]=w.completed;
        a[12]=w.cancelled; a[13]=w.hash; a[14]=w.maintenance; a[15]=w.migration;
        a[16]=w.clock==null ? -1 : w.clock.pendingCount();
        long next=w.clock==null ? Long.MAX_VALUE : w.clock.nextDeadline();
        a[17]=next==Long.MAX_VALUE ? -1 : next-w.tick;
        a[18]=w.event ? 1 : 0;
        if (++run.step==DeadlineRun.LENGTH) {
            a[19]=Arrays.hashCode(w.value);
            if (w.clock!=null && w.clock.pendingCount()!=0) throw new AssertionError("tail");
            for (long due:w.due) if (due!=Long.MAX_VALUE) throw new AssertionError("unprocessed");
            block++;
        }
        if (row!=rows.length) return;
        finished=1;
        run.close();
        try (var out=Files.newBufferedWriter(Path.of("ticks.csv"))) {
            out.write("block,step,server_tick,logic,wall,cpu,alloc,heap,qin,qout,calls,done,cancelled,hash,maintenance,migration,queued,next,event,state\n");
            for (long[] values:rows) {
                for (int i=0;i<values.length;i++) {
                    if (i>0) out.write(',');
                    out.write(Long.toString(values[i]));
                }
                out.write('\n');
            }
        } catch (IOException e) { throw new UncheckedIOException(e); }
        System.out.println("DEADLINE_OK rows="+row+" initBytes="+initBytes);
        server.halt(false);
    }
}
