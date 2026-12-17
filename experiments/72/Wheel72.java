import java.lang.management.ManagementFactory;

public final class Wheel72 {
    private static boolean churn;
    private static final int TICKS = 32;
    private static final int[] SIZES = {4096, 61440, 122880};
    private static final int[][] ORDERS = {
        {0, 1, 2}, {2, 1, 0}, {1, 2, 0}, {0, 2, 1}, {2, 0, 1}, {1, 0, 2}
    };
    private static final Runtime RUNTIME = Runtime.getRuntime();

    private static final class Digest implements Line71.Hooks {
        long h;
        int made;

        void reset() { h = 1; made = 0; }

        // The cancel hook is the before callback; it never cancels.
        @Override public boolean cancel(Line71 world, int i) {
            h = 31 * h + i;
            return false;
        }

        @Override public void finished(Line71 world, int i) {
            h = 31 * h + i;
            made++;
        }
    }

    private static final class Samples {
        Line71 world;
        long buildNs, buildB;
        final int[] made = new int[TICKS];
        final long[] hash = new long[TICKS], wall = new long[TICKS], cpu = new long[TICKS],
                     alloc = new long[TICKS], heap = new long[TICKS];
    }

    private static com.sun.management.ThreadMXBean meters() {
        if (!(ManagementFactory.getThreadMXBean() instanceof com.sun.management.ThreadMXBean bean)
                || !bean.isCurrentThreadCpuTimeSupported()
                || !bean.isThreadAllocatedMemorySupported()) {
            throw new AssertionError("Thread CPU and allocation counters are required");
        }
        if (!bean.isThreadCpuTimeEnabled()) bean.setThreadCpuTimeEnabled(true);
        if (!bean.isThreadAllocatedMemoryEnabled()) bean.setThreadAllocatedMemoryEnabled(true);
        return bean;
    }

    private static Line71 create(int arm, int n, int scenario) {
        Line71 world = switch (arm) {
            case 0 -> new Line71.Eager(n);
            case 1 -> new Line71.Projected(n);
            case 2 -> new Line71.Wheel(n);
            default -> throw new AssertionError("arm " + arm);
        };
        for (int i = 0; i < n; i++) {
            boolean active = churn || scenario >= 2 || (scenario == 1 && (i & 63) == 0);
            world.put(i, active ? 16 : 0);
            world.power(i, true);
            if (!churn && scenario == 3) {
                world.anchor(i, i & 7);
                world.update(i);
            }
            world.save(i);
        }
        return world;
    }

    private static int edits(int n, int scenario) {
        if (!churn) return 0;
        return switch (scenario) {
            case 0 -> 0;
            case 1 -> 1;
            case 2 -> n / 64;
            case 3 -> n / 8;
            case 4 -> n;
            default -> throw new AssertionError("scenario " + scenario);
        };
    }

    private static void step(Line71 world, int t, int m, Digest hooks) {
        if (churn) {
            for (int k = 0; k < m; k++) {
                int i = (int) ((k * 1597L + t * 811L) % world.n);
                world.power(i, !world.powered(i));
            }
        }
        world.tick(hooks);
    }

    private static void measure(Samples s, int arm, int n, int scenario, int m,
                                Digest hooks, com.sun.management.ThreadMXBean bean, long tid) {
        long a0 = bean.getThreadAllocatedBytes(tid);
        long w0 = System.nanoTime();
        Line71 world = create(arm, n, scenario);
        long w1 = System.nanoTime();
        long a1 = bean.getThreadAllocatedBytes(tid);
        s.world = world;
        s.buildNs = w1 - w0;
        s.buildB = a1 - a0;
        if (a0 < 0 || s.buildB < 0 || s.buildNs < 0) throw new AssertionError("build counters");

        for (int t = 0; t < TICKS; t++) {
            hooks.reset();
            a0 = bean.getThreadAllocatedBytes(tid);
            long c0 = bean.getCurrentThreadCpuTime();
            w0 = System.nanoTime();
            step(world, t, m, hooks);
            w1 = System.nanoTime();
            long c1 = bean.getCurrentThreadCpuTime();
            a1 = bean.getThreadAllocatedBytes(tid);

            // Keep zero durations from coarse clocks; do not clamp or retry.
            s.wall[t] = w1 - w0;
            s.cpu[t] = c1 - c0;
            s.alloc[t] = a1 - a0;
            s.heap[t] = RUNTIME.totalMemory() - RUNTIME.freeMemory();
            s.made[t] = hooks.made;
            s.hash[t] = hooks.h;
            if (a0 < 0 || c0 < 0 || s.wall[t] < 0 || s.cpu[t] < 0 || s.alloc[t] < 0) {
                throw new AssertionError("tick counters");
            }
        }
    }

    private static void verify(Samples[] byArm, int n, int scenario, int b, int m, Digest hooks) {
        Line71 ref = create(0, n, scenario);
        for (int t = 0; t < TICKS; t++) {
            hooks.reset();
            step(ref, t, m, hooks);
            for (int arm = 0; arm < byArm.length; arm++) {
                Samples s = byArm[arm];
                if (s.made[t] != hooks.made || s.hash[t] != hooks.h) {
                    throw mismatch(n, scenario, b, arm, "tick", t);
                }
            }
        }
        for (int arm = 0; arm < byArm.length; arm++) {
            Line71 world = byArm[arm].world;
            for (int i = 0; i < n; i++) {
                if (world.qty(i) != ref.qty(i) || world.output(i) != ref.output(i)
                        || world.work(i) != ref.work(i) || world.dirty(i) != ref.dirty(i)
                        || world.powered(i) != ref.powered(i) || world.sinkDirty(i) != ref.sinkDirty(i)) {
                    throw mismatch(n, scenario, b, arm, "slot", i);
                }
            }
        }
    }

    private static AssertionError mismatch(int n, int scenario, int b, int arm, String kind, int i) {
        return new AssertionError("n=" + n + " scenario=" + scenario + " b=" + b
                + " arm=" + arm + " " + kind + "=" + i);
    }

    private static void emit(StringBuilder csv, Samples[] byArm, int[] order,
                             int job, int n, int scenario, int b, int m) {
        csv.setLength(0);
        for (int arm : order) {
            Samples s = byArm[arm];
            for (int t = 0; t < TICKS; t++) {
                csv.append(job).append(',').append(n).append(',').append(scenario).append(',')
                   .append(b).append(',').append(arm).append(',').append(t).append(',')
                   .append(m).append(',').append(s.made[t]).append(',').append(s.hash[t]).append(',')
                   .append(s.buildNs).append(',').append(s.buildB).append(',').append(s.wall[t]).append(',')
                   .append(s.cpu[t]).append(',').append(s.alloc[t]).append(',').append(s.heap[t]).append('\n');
            }
        }
        System.out.print(csv.toString());
    }

    public static void main(String[] args) { run(args,false); }

    static void run(String[] args,boolean varied) {
        churn=varied;
        if (args.length != 1 || args[0].length() != 1
                || args[0].charAt(0) < '0' || args[0].charAt(0) > '3') {
            throw new AssertionError("Expected job 0..3");
        }
        int job = args[0].charAt(0) - '0';
        var bean = meters();
        long tid = Thread.currentThread().threadId();
        Samples[] byArm = {new Samples(), new Samples(), new Samples()};
        Digest timed = new Digest(), replay = new Digest();
        StringBuilder csv = new StringBuilder(16384);
        System.out.println("job,n,scenario,b,arm,t,edits,made,hash,build_ns,build_B,wall_ns,cpu_ns,alloc_B,heap_B");
        for (int n : SIZES) {
            for (int scenario = 0; scenario < (churn ? 5 : 4); scenario++) {
                int m = edits(n, scenario);
                for (int b = 0; b < 12; b++) {
                    int[] order = ORDERS[(b + job) % ORDERS.length];
                    for (int arm : order) measure(byArm[arm], arm, n, scenario, m, timed, bean, tid);
                    verify(byArm, n, scenario, b, m, replay);
                    emit(csv, byArm, order, job, n, scenario, b, m);
                    for (Samples s : byArm) s.world = null;
                }
            }
        }
    }
}
