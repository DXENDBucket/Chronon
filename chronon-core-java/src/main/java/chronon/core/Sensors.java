package chronon.core;

import java.util.ArrayList;
import java.util.List;

/**
 * Single-writer index for fixed sensors on a bounded plane. Entries contain
 * ordered geometric matches, never predicate results. Inclusive end cells
 * deliberately over-invalidate. A complete rebuild is just a new Sensors.
 */
public final class Sensors<T> {
    private static final int SIDE = 32; // 4-block cells, origin (-32,-32)
    private final long[] lastWrite = new long[SIDE * SIDE];
    private long clock = 1;

    static int cell(double x) {
        int i = (int)Math.floor(x / 4) + 8;
        if (i < 0 || i >= SIDE || !Double.isFinite(x)) throw new IllegalArgumentException("outside lab");
        return i;
    }

    public void changed(double x0, double z0, double x1, double z1) {
        int a = cell(x0), b = cell(x1), c = cell(z0), d = cell(z1);
        ++clock;
        for (int z = c; z <= d; z++)
            for (int x = a; x <= b; x++) lastWrite[z * SIDE + x] = clock;
    }

    public final class Slot {
        private final int a, b, c, d;
        private long saved;
        private final List<T> ordered = new ArrayList<>();

        public Slot(double x0, double z0, double x1, double z1) {
            a = cell(x0);
            b = cell(x1);
            c = cell(z0);
            d = cell(z1);
        }

        public List<T> read() {
            if (saved == 0) return null;
            if (saved != clock) {
                for (int z = c; z <= d; z++)
                    for (int x = a; x <= b; x++)
                        if (lastWrite[z * SIDE + x] > saved) return null;
                saved = clock;
            }
            return ordered;
        }

        // Only call from the single-threaded, non-mutating query phase.
        public List<T> begin() {
            saved = 0;
            ordered.clear();
            return ordered;
        }

        public void commit() { saved = clock; }

        /** Batched invalidation must be applied before the next read. */
        public void invalidate() { saved = 0; }
    }
}
