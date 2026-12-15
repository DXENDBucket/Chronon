package chronon;

import com.sun.management.ThreadMXBean;
import java.io.*;
import java.lang.management.ManagementFactory;
import java.nio.file.*;
import java.util.*;
import net.minecraft.server.MinecraftServer;

/** Main-thread counters for the isolated dedicated server. */
public final class Lab {
    public static int completed, calls, candidates, intersections, hits, adds, callbacks;
    public static long queryNs, queryStart, moveNs, moveStart;
    private static final ThreadMXBean bean = (ThreadMXBean)ManagementFactory.getThreadMXBean();
    private static final Runtime runtime = Runtime.getRuntime();
    private static final boolean enabled = Boolean.getBoolean("chronon.enabled");
    private static final List<String> rows = new ArrayList<>();
    private static final Queue<String> phases = new ArrayDeque<>();
    private static Fixture fixture;
    private static String phase;
    private static long start, cpu, alloc, setupNs, setupBytes;
    private static int age, step, warmup, samples, queue, lastDone;
    private static boolean active;

    public static void start(MinecraftServer server) {
        if (++age == 60) {
            if (!Boolean.getBoolean("chronon.lab")) return;
            try {
                phases.addAll(Files.readAllLines(Path.of("plan.csv")));
            } catch (IOException e) { throw new UncheckedIOException(e); }
            if (Boolean.getBoolean("chronon.sprint")) server.tickRateManager().requestGameToSprint(100000);
            rows.add("phase,n,q,dense,permille,warmup,samples,t,wall_ns,cpu_ns,alloc_B,heap_B,queue_in,queue_out,done,moved,crossed,reused,tested,returned,hash,move_batch_ns,query_batch_ns,calls,candidates,intersections,hits,adds,callbacks,callback_ns,level_ns,setup_ns,setup_B");
            active = true;
        }
        if (!active) return;
        if (fixture == null) {
            phase = phases.remove();
            var v = phase.split(",");
            warmup = Integer.parseInt(v[5]);
            samples = Integer.parseInt(v[6]);
            long before = bean.getCurrentThreadAllocatedBytes();
            long built = System.nanoTime();
            fixture = new Fixture(server.overworld(), Integer.parseInt(v[1]), Integer.parseInt(v[2]),
                                  v[3].equals("1"), Integer.parseInt(v[4]), enabled);
            setupNs = System.nanoTime() - built;
            setupBytes = bean.getCurrentThreadAllocatedBytes() - before;
            step = 0;
            System.out.println("CHRONON " + phase);
        }
        calls = candidates = intersections = hits = adds = callbacks = 0;
        queryNs = moveNs = 0;
        queue = server.getPendingTasksCount();
        cpu = bean.getCurrentThreadCpuTime();
        alloc = bean.getCurrentThreadAllocatedBytes();
        start = System.nanoTime();
        fixture.run(step);
    }

    public static void finish(MinecraftServer server) {
        if (!active) return;
        long wall = System.nanoTime() - start;
        long bytes = bean.getCurrentThreadAllocatedBytes() - alloc;
        long usedCpu = bean.getCurrentThreadCpuTime() - cpu;
        long heap = runtime.totalMemory() - runtime.freeMemory();
        if (step == 0 || step >= warmup) {
            rows.add(phase + "," + (step-warmup) + "," + wall + "," + usedCpu + "," + bytes + "," + heap
                + "," + queue + "," + server.getPendingTasksCount() + "," + (completed-lastDone)
                + "," + fixture.moved + "," + fixture.crossed + "," + fixture.reused + "," + fixture.tested
                + "," + fixture.returned + "," + fixture.fingerprint + "," + fixture.moveNs + "," + fixture.queryNs
                + "," + calls + "," + candidates + "," + intersections + "," + hits + "," + adds
                + "," + callbacks + "," + moveNs + "," + queryNs
                + "," + (step == 0 ? setupNs : 0) + "," + (step == 0 ? setupBytes : 0));
        }
        lastDone = completed;
        if (++step == warmup + samples) {
            fixture.checkTicking(step);
            fixture.clear();
            fixture = null;
            if (phases.isEmpty()) {
                active = false;
                try { Files.write(Path.of("ticks.csv"), rows); }
                catch (IOException e) { throw new UncheckedIOException(e); }
                server.halt(false);
            }
        }
    }
}
