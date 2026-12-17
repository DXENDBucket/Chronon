import java.lang.management.ManagementFactory;

public final class Events70 {
    private static final int[] SIZES = {4096, 61440, 122880};
    private static final int[] ORDER = {0, 1, 3, 2};
    private static final Runtime VM = Runtime.getRuntime();

    private record Event(int j, int key, int tick) {}
    private static final class State { long h; }

    // Even j is Before; odd j is Finished. Only Before may cancel its pair.
    private interface Listener {
        boolean on(State s, int j, int key);
        boolean on(State s, Event e);
    }

    private static boolean update(State s, int j, int key) {
        s.h = 31L * s.h + key + j;
        return false;
    }

    private static final class A implements Listener {
        public boolean on(State s, int j, int key) { return update(s, j, key); }
        public boolean on(State s, Event e) { return update(s, e.j(), e.key()); }
    }
    private static final class B implements Listener {
        public boolean on(State s, int j, int key) { return update(s, j, key); }
        public boolean on(State s, Event e) { return update(s, e.j(), e.key()); }
    }
    private static final class C implements Listener {
        public boolean on(State s, int j, int key) { return update(s, j, key); }
        public boolean on(State s, Event e) { return update(s, e.j(), e.key()); }
    }
    private static final class D implements Listener {
        public boolean on(State s, int j, int key) { return update(s, j, key); }
        public boolean on(State s, Event e) { return update(s, e.j(), e.key()); }
    }

    private static final Listener A0 = new A();
    private static final Listener[] ONE = {A0, A0, A0, A0};
    private static final Listener[] FOUR = {A0, new B(), new C(), new D()};
    private static volatile Event[] retained;

    private static int[] setup(int n) {
        int[] keys = new int[2 * n];
        for (int j = 0; j < keys.length; j++) keys[j] = (j * 7919 + 23) & 1048575;
        return keys;
    }

    private static void inline(State s, int[] keys) {
        // The inlined Before listener always returns false.
        long h = s.h;
        for (int j = 0; j < keys.length; j++) h = 31L * h + keys[j] + j;
        s.h = h;
    }

    // Separate invokeinterface sites keep fanout and escape profiles apart.
    // Both fanouts use the same receiver indexing and a single site for both phases.
    private static void primitive1(State s, int[] keys) {
        for (int j = 0; j < keys.length; j++)
            if (ONE[j & 3].on(s, j, keys[j]) && (j & 1) == 0) ++j;
    }
    private static void primitive4(State s, int[] keys) {
        for (int j = 0; j < keys.length; j++)
            if (FOUR[j & 3].on(s, j, keys[j]) && (j & 1) == 0) ++j;
    }
    private static void record1(State s, int[] keys, int tick) {
        for (int j = 0; j < keys.length; j++)
            if (ONE[j & 3].on(s, new Event(j, keys[j], tick)) && (j & 1) == 0) ++j;
    }
    private static void record4(State s, int[] keys, int tick) {
        for (int j = 0; j < keys.length; j++)
            if (FOUR[j & 3].on(s, new Event(j, keys[j], tick)) && (j & 1) == 0) ++j;
    }
    private static void escape1(State s, int[] keys, int tick, Event[] keep) {
        for (int j = 0; j < keys.length; j++) {
            Event e = new Event(j, keys[j], tick);
            keep[j] = e;
            if (ONE[j & 3].on(s, e) && (j & 1) == 0) ++j;
        }
    }
    private static void escape4(State s, int[] keys, int tick, Event[] keep) {
        for (int j = 0; j < keys.length; j++) {
            Event e = new Event(j, keys[j], tick);
            keep[j] = e;
            if (FOUR[j & 3].on(s, e) && (j & 1) == 0) ++j;
        }
    }

    private static void verify(int[] keys, int tick) {
        // The tick stamp distinguishes new references from stale slots.
        Event[] keep = retained;
        for (int j = 0; j < keys.length; j++) {
            Event e = keep[j];
            if (e == null || e.j() != j || e.key() != keys[j] || e.tick() != tick)
                throw new AssertionError("retention at slot " + j);
        }
    }

    private static void group(int job, int n, int fanout, com.sun.management.ThreadMXBean mx) {
        int[] keys = setup(n);
        Event[] keep = new Event[keys.length];
        retained = keep;
        State s = new State();
        long expected = 1;
        for (int j = 0; j < keys.length; j++) expected = expected * 31L + keys[j] + j;
        long[] rows = new long[12 * 4 * 8 * 8];
        int out = 0;

        for (int b = 0; b < 12; b++) {
            for (int p = 0; p < 4; p++) {
                int arm = (ORDER[p] + b + job) % 4;
                int mode = arm == 0 ? 0 : 2 * arm - (fanout == 1 ? 1 : 0);
                for (int t = 0; t < 8; t++) {
                    int tick = 1 + 32 * b + 8 * p + t;
                    s.h = 1;

                    // Nested counter windows; wall includes dispatch to the selected kernel.
                    long a0 = mx.getCurrentThreadAllocatedBytes();
                    long c0 = mx.getCurrentThreadCpuTime();
                    long w0 = System.nanoTime();
                    switch (mode) {
                        case 0 -> inline(s, keys);
                        case 1 -> primitive1(s, keys);
                        case 2 -> primitive4(s, keys);
                        case 3 -> record1(s, keys, tick);
                        case 4 -> record4(s, keys, tick);
                        case 5 -> escape1(s, keys, tick, keep);
                        case 6 -> escape4(s, keys, tick, keep);
                        default -> throw new AssertionError("mode");
                    }
                    long wall = System.nanoTime() - w0;
                    long c1 = mx.getCurrentThreadCpuTime();
                    long a1 = mx.getCurrentThreadAllocatedBytes();
                    // Absolute used heap after delivery, not a per-tick heap delta.
                    long heap = VM.totalMemory() - VM.freeMemory();

                    long hash = s.h;
                    if (hash != expected) throw new AssertionError("hash");
                    if (wall < 0 || c0 < 0 || c1 < c0 || a0 < 0 || a1 < a0 || heap < 0)
                        throw new AssertionError("counter");
                    if (arm == 3) verify(keys, tick);
                    rows[out++] = b;
                    rows[out++] = arm;
                    rows[out++] = t;
                    rows[out++] = hash;
                    rows[out++] = wall;
                    rows[out++] = c1 - c0;
                    rows[out++] = a1 - a0;
                    rows[out++] = heap;
                }
            }
        }
        if (out != rows.length) throw new AssertionError("row count");
        StringBuilder csv = new StringBuilder(32768);
        for (int i = 0; i < out; i += 8) {
            csv.append(job).append(',').append(n).append(',').append(fanout);
            for (int k = 0; k < 8; k++) csv.append(',').append(rows[i + k]);
            csv.append('\n');
        }
        System.out.print(csv.toString());
    }

    public static void main(String[] args) {
        if (args.length != 1 || args[0].length() != 1
                || args[0].charAt(0) < '0' || args[0].charAt(0) > '3')
            throw new AssertionError("job must be 0..3");
        int job = args[0].charAt(0) - '0';
        if (!(ManagementFactory.getThreadMXBean() instanceof com.sun.management.ThreadMXBean mx)
                || !mx.isCurrentThreadCpuTimeSupported() || !mx.isThreadAllocatedMemorySupported())
            throw new AssertionError("thread counters unavailable");
        if (!mx.isThreadCpuTimeEnabled()) mx.setThreadCpuTimeEnabled(true);
        if (!mx.isThreadAllocatedMemoryEnabled()) mx.setThreadAllocatedMemoryEnabled(true);

        System.out.println("job,n,fanout,block,arm,t,hash,wall_ns,cpu_ns,alloc_B,heap_B");
        for (int n : SIZES)
            for (int fanout = 1; fanout <= 4; fanout *= 4)
                group(job, n, fanout, mx);
    }
}
