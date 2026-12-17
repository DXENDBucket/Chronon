import java.lang.management.ManagementFactory;

public final class Stripe76 {
    private static final int BLOCKS = 12, TICKS = 32;
    private static final String[] ORDER = {"012", "210", "120", "021", "201", "102"};

    private static final class Sample {
        int edits, made, expanded, changes;
        long hash, editHash, wall, cpu, alloc, heap;
    }

    public static void main(String[] args) {
        run(args, 0);
    }

    static void run(String[] args, int suite) {
        if (suite < 0 || suite > 2) throw new AssertionError("suite " + suite);
        var threads = ManagementFactory.getThreadMXBean();
        if (!(threads instanceof com.sun.management.ThreadMXBean mx)
                || !mx.isCurrentThreadCpuTimeSupported()
                || !mx.isThreadAllocatedMemorySupported()) {
            throw new AssertionError("thread counters unavailable");
        }
        if (!mx.isThreadCpuTimeEnabled()) mx.setThreadCpuTimeEnabled(true);
        if (!mx.isThreadAllocatedMemoryEnabled()) mx.setThreadAllocatedMemoryEnabled(true);
        if (mx.getCurrentThreadCpuTime() < 0 || mx.getCurrentThreadAllocatedBytes() < 0) {
            throw new AssertionError("thread counters disabled");
        }

        var runtime = Runtime.getRuntime();
        var samples = new Sample[BLOCKS][3][TICKS];
        var buildNs = new long[BLOCKS][3];
        var buildBytes = new long[BLOCKS][3];
        var packed = new Packed75[3];
        for (var block : samples)
            for (var arm : block)
                for (int t = 0; t < TICKS; t++) arm[t] = new Sample();

        int initial = Packed75.pack(16, 0, 0, true, false, false);
        System.out.println("job,n,scenario,b,arm,t,edits,made,hash,editHash,expanded,changes,build_ns,build_B,wall_ns,cpu_ns,alloc_B,heap_B");
        int job=Integer.parseInt(args[0]);
        if (job<0 || job>3) throw new AssertionError("job");
        {
            for (int n = 61440; n <= 122880; n *= 2) {
                for (int scenario = 0; scenario < 4; scenario++) {
                    int layout = suite == 0 ? scenario : 0;
                    // Shift 31 maps every nonnegative slot index to zero.
                    int shift = switch (layout) {
                        case 0 -> 31;
                        case 1 -> 8;
                        case 2 -> 3;
                        case 3 -> 0;
                        default -> throw new AssertionError(layout);
                    };
                    int m = switch (scenario) {
                        case 0 -> 0;
                        case 1 -> 1;
                        case 2 -> n / 256;
                        case 3 -> n / 8;
                        default -> throw new AssertionError(scenario);
                    };
                    for (int b = 0; b < BLOCKS; b++) {
                        String order = ORDER[(b + job) % ORDER.length];
                        int[] flat = null;
                        for (int pos = 0; pos < 3; pos++) {
                            int arm = order.charAt(pos) - '0';
                            int[] f = null;
                            Packed75 p = null;

                            // Build includes allocation, per-slot initialization and initial compaction.
                            long a0 = mx.getCurrentThreadAllocatedBytes();
                            long w0 = System.nanoTime();
                            if (arm == 0) {
                                f = new int[n];
                                for (int i = 0; i < n; i++) f[i] = initial | (((i >>> shift) & 7) << 14);
                            } else {
                                p = new Packed75(n, arm == 1 ? 8 : 256, initial);
                                for (int i = 0; i < n; i++) {
                                    int state = initial | (((i >>> shift) & 7) << 14);
                                    if (state != initial) p.write(i, state);
                                }
                                p.compact();
                            }
                            long w1 = System.nanoTime();
                            long a1 = mx.getCurrentThreadAllocatedBytes();
                            buildNs[b][arm] = w1 - w0;
                            buildBytes[b][arm] = a1 - a0;
                            if (arm == 0) flat = f;
                            else packed[arm] = p;

                            for (int t = 0; t < TICKS; t++) {
                                Sample s = samples[b][arm][t];
                                long c0 = mx.getCurrentThreadCpuTime();
                                a0 = mx.getCurrentThreadAllocatedBytes();
                                w0 = System.nanoTime();
                                int edits = 0, made = 0;
                                long hash = 1, editHash = 0;
                                if (suite == 1) {
                                    for (int k = 0; k < m; k++) {
                                        int i = (int) ((k * 1597L + t * 811L) % n);
                                        if (p == null) f[i] ^= Packed75.POWER;
                                        else p.write(i, p.get(i) ^ Packed75.POWER);
                                    }
                                    edits = m;
                                } else if (suite == 2) {
                                    boolean disturb = (t & 7) == 0;
                                    if (disturb) {
                                        for (int k = 0; k < n / 256; k++) {
                                            int i = (k * 256 + t * 7) % n;
                                            if (p == null) {
                                                f[i] ^= Packed75.POWER;
                                                int mid = f[i];
                                                editHash += mid;
                                                f[i] = mid ^ Packed75.POWER;
                                            } else {
                                                p.write(i, p.get(i) ^ Packed75.POWER);
                                                int mid = p.get(i);
                                                editHash += mid;
                                                p.write(i, mid ^ Packed75.POWER);
                                            }
                                        }
                                        edits = 2 * (n / 256);
                                    }
                                    if (p != null && (scenario == 1 || (scenario == 2 && disturb)
                                            || (scenario == 3 && t == 16))) p.compact();
                                }
                                if (p == null) {
                                    for (int i = 0; i < n; i++) {
                                        int old = f[i], next = Packed75.advance(old);
                                        f[i] = next;
                                        if (((old ^ next) & Packed75.INPUT) != 0) {
                                            hash = 961 * hash + 32L * i;
                                            made++;
                                        }
                                    }
                                } else {
                                    p.tick();
                                }
                                w1 = System.nanoTime();
                                a1 = mx.getCurrentThreadAllocatedBytes();
                                long c1 = mx.getCurrentThreadCpuTime();

                                s.wall = w1 - w0;
                                s.cpu = c1 - c0;
                                s.alloc = a1 - a0;
                                s.heap = runtime.totalMemory() - runtime.freeMemory();
                                s.edits = edits;
                                s.made = p == null ? made : p.made;
                                s.hash = p == null ? hash : p.hash;
                                s.editHash = editHash;
                                s.expanded = p == null ? 0 : p.expanded;
                                s.changes = p == null ? 0 : p.changes;
                            }
                        }
                        verify(samples[b], flat, packed);
                        packed[1] = packed[2] = null;
                    }

                    // Report warmup blocks 0 through 5 as well as blocks 6 through 11.
                    for (int b = 0; b < BLOCKS; b++) {
                        String order = ORDER[(b + job) % ORDER.length];
                        for (int pos = 0; pos < 3; pos++) {
                            int arm = order.charAt(pos) - '0';
                            for (int t = 0; t < TICKS; t++) {
                                Sample s = samples[b][arm][t];
                                System.out.println(job + "," + n + "," + scenario + "," + b + "," + arm + "," + t
                                        + "," + s.edits + "," + s.made + "," + s.hash + "," + s.editHash
                                        + "," + s.expanded + "," + s.changes + "," + buildNs[b][arm]
                                        + "," + buildBytes[b][arm] + "," + s.wall + "," + s.cpu
                                        + "," + s.alloc + "," + s.heap);
                            }
                        }
                    }
                }
            }
        }
    }

    private static void verify(Sample[][] block, int[] flat, Packed75[] packed) {
        for (int arm = 1; arm < 3; arm++) {
            for (int t = 0; t < TICKS; t++) {
                Sample a = block[0][t], b = block[arm][t];
                if (a.made != b.made || a.hash != b.hash || a.editHash != b.editHash) {
                    throw new AssertionError("tick mismatch: arm=" + arm + ", t=" + t);
                }
            }
            for (int i = 0; i < flat.length; i++) {
                if (flat[i] != packed[arm].get(i)) {
                    throw new AssertionError("final state mismatch: arm=" + arm + ", slot=" + i);
                }
            }
        }
    }
}
