import java.lang.management.ManagementFactory;

public final class Affine74 {
    private static final int[] SIZES = {4096, 61440, 122880};
    private static final String[] ORDERS = {"012", "210", "120", "021", "201", "102"};
    private static final int TICKS = 32;
    private static final int BLOCKS = 12;
    private static volatile long[][] input;

    private static final class Table {
        final long[] mul = new long[256];
        final long[] add = new long[256];
        final long[] scale = new long[256];
        final long fullMul;
        final long fullAdd;
        final long fullScale;

        Table() {
            // Append the two actions for each selected offset in increasing order.
            for (int mask = 0; mask < 256; mask++) {
                long m = 1, a = 0, s = 0;
                for (int d = 0; d < 8; d++) {
                    if ((mask & (1 << d)) == 0) continue;
                    for (int action = 0; action < 2; action++) {
                        m = 31 * m;
                        a = 31 * a + d;
                        s = 31 * s + 1;
                    }
                }
                mul[mask] = m;
                add[mask] = a;
                scale[mask] = s;
            }
            long m = 1, a = 0, s = 0;
            for (int d = 0; d < 64; d++) {
                for (int action = 0; action < 2; action++) {
                    m = 31 * m;
                    a = 31 * a + d;
                    s = 31 * s + 1;
                }
            }
            fullMul = m;
            fullAdd = a;
            fullScale = s;
        }
    }

    private static long direct(long h, long bits, int width, long base) {
        for (int d = 0; d < width; d++) {
            if (((bits >>> d) & 1L) != 0) {
                h = 31 * h + (base + d);
                h = 31 * h + (base + d);
            }
        }
        return h;
    }

    private static void verify(Table table) {
        long[] starts = {0, 1, -17, 0x0123456789ABCDEFL, Long.MIN_VALUE, Long.MAX_VALUE};
        long[] bases = {0, 8, 56, 122816, -37, Long.MIN_VALUE, Long.MAX_VALUE};
        for (long start : starts) {
            for (long base : bases) {
                for (int mask = 0; mask < 256; mask++) {
                    long actual = table.mul[mask] * start + table.add[mask]
                            + table.scale[mask] * base;
                    if (actual != direct(start, mask, 8, base)) {
                        throw new AssertionError("byte transform: " + mask);
                    }
                }
                long actual = table.fullMul * start + table.fullAdd + table.fullScale * base;
                if (actual != direct(start, -1L, 64, base)) {
                    throw new AssertionError("full-word transform");
                }
            }
        }
    }

    private static long[][] makeInput(int n, int scenario) {
        long[][] data = new long[TICKS][n / 64];
        long pattern = 0x0101010101010101L;
        for (int t = 0; t < TICKS; t++) {
            for (int w = 0; w < data[t].length; w++) {
                int offset = (w * 7 + t * 13) & 63;
                data[t][w] = switch (scenario) {
                    case 0 -> 0L;
                    case 1 -> 1L << offset;
                    case 2 -> (pattern << offset) | (pattern >>> ((64 - offset) & 63));
                    case 3 -> ((w + t) & 7) == 0 ? -1L : 0L;
                    case 4 -> -1L;
                    default -> throw new AssertionError("scenario");
                };
            }
        }
        return data;
    }

    private static long enumerate(long h, long bits, int base) {
        // Each iteration clears one bit, so there are at most 64 iterations.
        while (bits != 0) {
            int i = base + Long.numberOfTrailingZeros(bits);
            h = 31 * h + i;
            h = 31 * h + i;
            bits &= bits - 1;
        }
        return h;
    }

    private static long byByte(long h, long bits, int base, Table table) {
        // Find and clear the lowest nonzero byte, at most eight times.
        while (bits != 0) {
            int shift = Long.numberOfTrailingZeros(bits) & ~7;
            int mask = (int) (bits >>> shift) & 255;
            h = table.mul[mask] * h + table.add[mask] + table.scale[mask] * (base + shift);
            bits &= ~(255L << shift);
        }
        return h;
    }

    private static long run(int arm, long[] words, long h, Table table) {
        switch (arm) {
            case 0:
                for (int w = 0; w < words.length; w++) {
                    h = enumerate(h, words[w], w * 64);
                }
                break;
            case 1:
                for (int w = 0; w < words.length; w++) {
                    h = byByte(h, words[w], w * 64, table);
                }
                break;
            case 2:
                for (int w = 0; w < words.length; w++) {
                    long bits = words[w];
                    if (bits == 0) continue;
                    int base = w * 64;
                    if (bits == -1L) {
                        h = table.fullMul * h + table.fullAdd + table.fullScale * base;
                    } else if (Long.bitCount(bits) <= 8) {
                        h = enumerate(h, bits, base);
                    } else {
                        h = byByte(h, bits, base, table);
                    }
                }
                break;
            default:
                throw new AssertionError("arm");
        }
        return h;
    }

    private static void group(int job, int n, int scenario,
                              com.sun.management.ThreadMXBean bean, Runtime runtime,Table table,long tableNs) {


        long[][] data = makeInput(n, scenario);
        long[] expected = new long[TICKS];
        for (int t = 0; t < TICKS; t++) {
            long h = 1L + t;
            for (int w = 0; w < data[t].length; w++) {
                h = direct(h, data[t][w], 64, w * 64);
            }
            expected[t] = h;
        }
        input = data;

        long[][] rows = new long[BLOCKS * 3 * TICKS][8];
        int index = 0;
        for (int b = 0; b < BLOCKS; b++) {
            // Blocks 0 through 5 are warmup and are recorded as well.
            String order = ORDERS[(b + job) % ORDERS.length];
            for (int position = 0; position < 3; position++) {
                int arm = order.charAt(position) - '0';
                for (int t = 0; t < TICKS; t++) {
                    // Counter windows nest: allocation, CPU, then wall time.
                    long alloc0 = bean.getCurrentThreadAllocatedBytes();
                    long cpu0 = bean.getCurrentThreadCpuTime();
                    long wall0 = System.nanoTime();
                    long hash = run(arm, input[t], 1L + t, table);
                    long wall = System.nanoTime() - wall0;
                    long cpu1 = bean.getCurrentThreadCpuTime();
                    long alloc1 = bean.getCurrentThreadAllocatedBytes();
                    long heap = runtime.totalMemory() - runtime.freeMemory();

                    if (hash != expected[t]) {
                        throw new AssertionError("hash: n=" + n + ", scenario=" + scenario
                                + ", block=" + b + ", arm=" + arm + ", t=" + t);
                    }
                    if (wall < 0 || cpu0 < 0 || cpu1 < cpu0
                            || alloc0 < 0 || alloc1 < alloc0 || heap < 0) {
                        throw new AssertionError("measurement counters");
                    }
                    long[] row = rows[index++];
                    row[0] = b;
                    row[1] = arm;
                    row[2] = t;
                    row[3] = hash;
                    row[4] = wall;
                    row[5] = cpu1 - cpu0;
                    row[6] = alloc1 - alloc0;
                    row[7] = heap;
                }
            }
        }
        if (index != rows.length) throw new AssertionError("sample count");

        // Report setup time only on the first row of each group.
        String prefix = job + "," + n + "," + scenario + ",";
        for (int i = 0; i < rows.length; i++) {
            long[] r = rows[i];
            System.out.println(prefix + r[0] + "," + r[1] + "," + r[2] + "," + r[3]
                    + "," + tableNs + "," + r[4] + "," + r[5]
                    + "," + r[6] + "," + r[7]);
        }
    }

    public static void main(String[] args) {
        if (args.length != 1 || args[0].length() != 1
                || args[0].charAt(0) < '0' || args[0].charAt(0) > '3') {
            throw new AssertionError("expected job 0..3");
        }
        int job = args[0].charAt(0) - '0';
        if (!(ManagementFactory.getThreadMXBean() instanceof com.sun.management.ThreadMXBean bean)
                || !bean.isCurrentThreadCpuTimeSupported()
                || !bean.isThreadAllocatedMemorySupported()) {
            throw new AssertionError("required thread counters unavailable");
        }
        if (!bean.isThreadCpuTimeEnabled()) bean.setThreadCpuTimeEnabled(true);
        if (!bean.isThreadAllocatedMemoryEnabled()) bean.setThreadAllocatedMemoryEnabled(true);
        long tableStart = System.nanoTime();
        Table table = new Table();
        long tableNs = System.nanoTime() - tableStart;
        if (tableNs < 0) throw new AssertionError("table clock");
        verify(table);
        Runtime runtime = Runtime.getRuntime();
        System.out.println("job,n,scenario,b,arm,t,hash,table_ns,wall_ns,cpu_ns,alloc_B,heap_B");
        for (int n : SIZES) {
            for (int scenario = 0; scenario < 5; scenario++) {
                group(job, n, scenario, bean, runtime,table,tableNs);
            }
        }
    }
}
