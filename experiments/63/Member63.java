import java.lang.management.ManagementFactory;
import java.util.IdentityHashMap;

public class Member63 {
    static final int TICKS = 32;
    static final int[] SIZES = {4096, 55296};
    static final int[] WILLIAMS = {0, 1, 3, 2};
    static final long MASK = (1L << 48) - 1;
    static final Runtime RT = Runtime.getRuntime();
    static Machine[] machines, refs;
    static IdentityHashMap<Machine, Boolean> members;
    static com.sun.management.ThreadMXBean meter;
    static long tid, tickHash;
    static int tickHits, tickMade;

    static final class Machine {
        final int id;
        boolean permit = true;
        int progress;
        Machine(int id) { this.id = id; }
    }

    static long[] setup(int n, int layout) {
        Machine[] allocated = new Machine[n];
        int[] order = new int[n];
        members = new IdentityHashMap<>(n);
        for (int i = 0; i < n; i++) {
            allocated[i] = new Machine(i);
            members.put(allocated[i], Boolean.TRUE);
            order[i] = i;
        }
        // Shuffle traversal indices, not object addresses.
        if (layout == 1) {
            long seed = 1002026L;
            for (int i = n - 1; i > 0; i--) {
                seed = (seed * 25214903917L + 11L) & MASK;
                int j = (int) ((seed >>> 16) % (i + 1));
                int x = order[i]; order[i] = order[j]; order[j] = x;
            }
        }
        machines = new Machine[n];
        for (int i = 0; i < n; i++) machines[i] = allocated[order[i]];
        refs = machines.clone();
        // Python oracle: p = (t + 1) % 8; h = 1 at each tick.
        // For id in order: h = (31*h + 16*id + p) % (1 << 64).
        // To match signed CSV, subtract 1 << 64 if h >= 1 << 63.
        long[] expected = new long[8];
        for (int p = 0; p < 8; p++) {
            long h = 1;
            for (int id : order) h = 31 * h + 16L * id + p;
            expected[p] = h;
        }
        return expected;
    }

    static void tick(int arm) {
        int hits = 0, made = 0;
        long h = 1;
        for (int i = 0; i < machines.length; i++) {
            Machine m = machines[i];
            int p = m.progress = (m.progress + 1) & 7;
            if (p == 0) made++;
            boolean hit = switch (arm) {
                case 0 -> true; // Direct path: no membership notification.
                case 1 -> members.containsKey(m);
                case 2 -> m.permit;
                case 3 -> refs[i] == m;
                default -> throw new AssertionError("arm");
            };
            // Inline the ordered callback fold. An odd delta on the first miss
            // and even deltas thereafter guarantee distinct digest parity.
            h = 31 * h + 16L * m.id + p;
            if (hit) hits++;
            else h += hits == i ? 9 : 8;
        }
        tickHits = hits;
        tickMade = made;
        tickHash = h;
    }

    static void block(int arm, long[][] rows, int base) {
        for (Machine m : machines) m.progress = 0;
        for (int t = 0; t < TICKS; t++) {
            long a0 = meter.getThreadAllocatedBytes(tid);
            long c0 = meter.getCurrentThreadCpuTime();
            long w0 = System.nanoTime();
            tick(arm);
            long w = System.nanoTime() - w0;
            long c = meter.getCurrentThreadCpuTime() - c0;
            long a = meter.getThreadAllocatedBytes(tid) - a0;
            long[] row = rows[base + t];
            row[0] = w; row[1] = c; row[2] = a;
            row[3] = RT.totalMemory() - RT.freeMemory();
            row[4] = tickHits; row[5] = tickMade; row[6] = tickHash;
        }
    }

    static void check(long[][] rows, int base, int count, int n, long[] expected) {
        long totalMade = 0;
        for (int i = 0; i < count; i++) {
            int p = (i + 1) & 7;
            long[] r = rows[base + i];
            if (r[0] < 0 || r[1] < 0 || r[2] < 0 || r[3] < 0 || r[4] != n
                    || r[5] != (p == 0 ? n : 0) || r[6] != expected[p])
                throw new AssertionError("tick mismatch");
            totalMade += r[5];
        }
        if (totalMade != (long) n * (count / 8)) throw new AssertionError("total made");
    }

    public static void main(String[] args) {
        if (args.length != 1 || args[0].length() != 1
                || args[0].charAt(0) < '0' || args[0].charAt(0) > '3')
            throw new AssertionError("expected process number 0..3");
        int process = args[0].charAt(0) - '0';
        if (!(ManagementFactory.getThreadMXBean() instanceof com.sun.management.ThreadMXBean m)
                || !m.isCurrentThreadCpuTimeSupported() || !m.isThreadAllocatedMemorySupported())
            throw new AssertionError("required thread counters unavailable");
        meter = m;
        meter.setThreadCpuTimeEnabled(true);
        meter.setThreadAllocatedMemoryEnabled(true);
        tid = Thread.currentThread().threadId();
        if (meter.getCurrentThreadCpuTime() < 0 || meter.getThreadAllocatedBytes(tid) < 0)
            throw new AssertionError("invalid thread counters");
        long[][] warm = new long[TICKS][7], rows = new long[4 * 16 * TICKS][7];
        setup(17, 0);
        Machine victim = machines[4];
        members.remove(victim);
        victim.permit = false;
        refs[4] = machines[3];
        for (int arm = 1; arm < 4; arm++) {
            tick(arm);
            if (tickHits != 16) throw new AssertionError("missing witness");
        }
        int base = 0;
        for (int n : SIZES) for (int layout = 0; layout < 2; layout++) {
            long[] expected = setup(n, layout);
            for (int arm = 0; arm < 4; arm++) for (int b = 0; b < 4; b++) {
                block(arm, warm, 0);
                check(warm, 0, TICKS, n, expected);
            }
            int start = base;
            for (int r = 0; r < 4; r++) for (int p = 0; p < 4; p++, base += TICKS)
                block((WILLIAMS[p] + process + r) & 3, rows, base);
            check(rows, start, base - start, n, expected);
        }
        // Indices are zero-based; made is the completion count for this tick.
        System.out.println("n,layout,round,position,arm,t,wall_ns,cpu_ns,alloc_B,heap_B,hits,made,hash");
        base = 0;
        for (int n : SIZES) for (int l = 0; l < 2; l++)
            for (int r = 0; r < 4; r++) for (int p = 0; p < 4; p++) {
                char arm = "PHFR".charAt((WILLIAMS[p] + process + r) & 3);
                String prefix = n + "," + (l == 0 ? "linear" : "shuffled") + "," + r + "," + p + "," + arm + ",";
                for (int t = 0; t < TICKS; t++) {
                    long[] x = rows[base++];
                    System.out.println(prefix + t + "," + x[0] + "," + x[1] + "," + x[2] + "," + x[3]
                            + "," + x[4] + "," + x[5] + "," + x[6]);
                }
            }
    }
}
