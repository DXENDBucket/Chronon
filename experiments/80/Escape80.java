import java.lang.management.ManagementFactory;
import com.sun.management.ThreadMXBean;

public final class Escape80 {
    private static final int N = 61_440, TICKS = 32, BLOCKS = 12, INPUT = 16;
    private static final int[] CUTS = {0, 8, 24, 31};
    private static final Runtime HEAP = Runtime.getRuntime();

    private static final class Listener implements Line71.Hooks {
        long hash;
        int t, attempts, made, seen;
        boolean active;

        void reset(int tick) {
            t = tick;
            hash = 1;
            attempts = made = 0;
            seen = -1;
        }

        @Override public boolean cancel(Line71 world, int i) {
            hash = 31 * hash + i;
            attempts++;
            if (!active) return false;
            if (i == 0) seen = world.work(1);
            return i % 257 == 0 && t % 8 == 7;
        }

        @Override public void finished(Line71 world, int i) {
            hash = 31 * hash + i;
            made++;
        }
    }

    private static ThreadMXBean meter() {
        if (!(ManagementFactory.getThreadMXBean() instanceof ThreadMXBean m)
                || !m.isCurrentThreadCpuTimeSupported()
                || !m.isThreadAllocatedMemorySupported()) {
            throw new AssertionError("thread counters unavailable");
        }
        if (!m.isThreadCpuTimeEnabled()) m.setThreadCpuTimeEnabled(true);
        if (!m.isThreadAllocatedMemoryEnabled()) m.setThreadAllocatedMemoryEnabled(true);
        return m;
    }

    private static Line71.Eager run(int job, int scenario, int b, int arm,
                                    ThreadMXBean m, long tid, long[][] rows, int base) {
        int cut = CUTS[scenario];
        Listener listener = new Listener();
        Line71.Eager eager = null;
        Packed75 packed = null;
        int initial = Packed75.pack(INPUT, 0, 0, true, false, false);

        // Build counters cover the initial model constructor only.
        long buildStartB = m.getThreadAllocatedBytes(tid);
        long buildStart = System.nanoTime();
        if (arm == 0) eager = new Line71.Eager(N);
        else packed = new Packed75(N, 256, initial);

        if (eager != null) {
            for (int i = 0; i < N; i++) {
                eager.put(i, INPUT);
                eager.power(i, true);
                eager.save(i);
            }
        } else {
            for (int i = 0; i < N; i++) {
                // Apply put, power, and save to the slot before publishing it.
                int v = packed.get(i);
                v = (v & ~Packed75.INPUT) | INPUT | Packed75.DIRTY;
                v |= Packed75.POWER;
                v &= ~(Packed75.DIRTY | Packed75.STORED);
                packed.write(i, v);
            }
        }

        long buildNs = System.nanoTime() - buildStart;
        long buildB = m.getThreadAllocatedBytes(tid) - buildStartB;
        for (int t = 0; t < TICKS; t++) {
            listener.reset(t);
            long openNs = 0;
            long allocStart = m.getThreadAllocatedBytes(tid);
            long cpuStart = m.getCurrentThreadCpuTime();
            long wallStart = System.nanoTime();
            if (t == cut) {
                listener.active = true;
                if (packed != null) {
                    long openStart = System.nanoTime();
                    eager = packed.open();
                    openNs = System.nanoTime() - openStart;
                    packed = null;
                }
            }
            if (packed != null) packed.tick();
            else eager.tick(listener);
            long wallNs = System.nanoTime() - wallStart;
            long cpuNs = m.getCurrentThreadCpuTime() - cpuStart;
            long allocB = m.getThreadAllocatedBytes(tid) - allocStart;
            long heapB = HEAP.totalMemory() - HEAP.freeMemory();

            long[] r = rows[base + t];
            r[0] = job;
            r[1] = scenario;
            r[2] = b;
            r[3] = arm;
            r[4] = t;
            r[5] = packed != null ? packed.made : listener.attempts;
            r[6] = packed != null ? packed.made : listener.made;
            r[7] = packed != null ? packed.hash : listener.hash;
            r[8] = packed != null ? -1 : listener.seen;
            r[9] = openNs;
            r[10] = buildNs;
            r[11] = buildB;
            r[12] = wallNs;
            r[13] = cpuNs;
            r[14] = allocB;
            r[15] = heapB;
        }
        if (packed != null || eager == null) throw new AssertionError("missing handover");
        return eager;
    }

    private static void verify(Line71 a, Line71 b, long[][] rows, int base) {
        for (int t = 0; t < TICKS; t++) {
            long[] x = rows[base + t], y = rows[base + TICKS + t];
            for (int c = 5; c <= 8; c++) {
                if (x[c] != y[c]) {
                    throw new AssertionError("scenario=" + x[1] + " block=" + x[2]
                            + " tick=" + t + " column=" + c + ": " + x[c] + " != " + y[c]);
                }
            }
            // Slot 1 has not taken its turn: it is at 7 on a normal due tick,
            // but at 0 when slot 0 retries immediately after cancellation.
            if (x[8] != -1 && (t < CUTS[(int) x[1]] || x[8] != (t & 7))) {
                throw new AssertionError("listener read at tick " + t + ": " + x[8]);
            }
        }
        if (a.time() != TICKS || a.time() != b.time()) throw new AssertionError("clock");
        for (int i = 0; i < N; i++) {
            if (Packed75.read(a, i) != Packed75.read(b, i)) {
                throw new AssertionError("final state at slot " + i);
            }
        }
    }

    public static void main(String[] args) {
        int job = Integer.parseInt(args[0]);
        ThreadMXBean m = meter();
        long tid = Thread.currentThread().threadId();
        long[][] rows = new long[CUTS.length * BLOCKS * 2 * TICKS][16];
        int base = 0;
        for (int scenario = 0; scenario < CUTS.length; scenario++) {
            // Blocks 0 through 5 warm up; all blocks are retained.
            for (int b = 0; b < BLOCKS; b++, base += 2 * TICKS) {
                int first = (b + job) & 1;
                Line71 a = run(job, scenario, b, first, m, tid, rows, base);
                Line71 z = run(job, scenario, b, first ^ 1, m, tid, rows, base + TICKS);
                verify(a, z, rows, base);
            }
        }
        System.out.println("job,scenario,b,arm,t,attempts,made,hash,seen,open_ns,build_ns,build_B,wall_ns,cpu_ns,alloc_B,heap_B");
        StringBuilder line = new StringBuilder(192);
        for (long[] row : rows) {
            line.setLength(0);
            for (int c = 0; c < row.length; c++) {
                if (c != 0) line.append(',');
                line.append(row[c]);
            }
            System.out.println(line);
        }
    }
}
