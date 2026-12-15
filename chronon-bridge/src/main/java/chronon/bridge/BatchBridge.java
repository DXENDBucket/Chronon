package chronon.bridge;

import chronon.core.DirtyGrid;
import java.nio.ByteBuffer;
import java.util.Objects;

/**
 * Thread-confined batch of fixed sensors. A flush must precede any reads.
 * Query every slot or invalidate all flagged slots before starting the next batch.
 * There are no native pointers or entity references retained by Rust.
 */
public final class BatchBridge {
    public enum Backend { JAVA, RUST }
    private final Thread owner = Thread.currentThread();
    private final ByteBuffer frame;
    private final int count;
    private final Backend backend;
    private final DirtyGrid reference = new DirtyGrid();
    private int defined, used;
    private boolean ready;

    public BatchBridge(int count, int maxWrites, Backend backend) {
        if (count < 0 || maxWrites < 0) throw new IllegalArgumentException("negative dimensions");
        this.backend = Objects.requireNonNull(backend);
        if (backend == Backend.RUST) Native.load();
        this.count = count;
        used = Math.multiplyExact(5, count);
        frame = ByteBuffer.allocateDirect(Math.max(1, Math.addExact(used, Math.multiplyExact(4, maxWrites))));
    }

    // Never try the process search path. An explicit Rust run must fail visibly
    // if the selected binary is absent, so no Java data is mislabeled as Rust.
    private static final class Native {
        static {
            String path = System.getProperty("chronon.native");
            if (path == null) throw new UnsatisfiedLinkError("set -Dchronon.native=<absolute library path>");
            System.load(path);
        }
        static void load() {}
    }

    private static native int invalidateV1(ByteBuffer frame, int queries, int used);

    private void checkOwner() {
        if (Thread.currentThread() != owner) throw new IllegalStateException("batch changed thread");
    }

    public void sensor(double x0, double z0, double x1, double z1) {
        checkOwner();
        if (defined == count) throw new IllegalStateException("all slots defined");
        DirtyGrid.pack(frame, 4 * defined, x0, z0, x1, z1);
        defined++;
    }

    public void change(double x0, double z0, double x1, double z1) {
        checkOwner();
        if (frame.capacity() - used < 4) throw new IllegalStateException("change buffer full");
        DirtyGrid.pack(frame, used, x0, z0, x1, z1);
        used += 4;
        ready = false;
    }

    public void flush() {
        checkOwner();
        if (defined != count) throw new IllegalStateException("missing sensors");
        ready = false;
        if (backend == Backend.RUST) {
            int code = invalidateV1(frame, count, used);
            if (code != 0) throw new IllegalStateException("native invalidation failed " + code);
        } else {
            reference.invalidate(frame, count, used);
        }
        used = 5 * count;
        ready = true;
    }

    public boolean dirty(int slot) {
        checkOwner();
        if (!ready) throw new IllegalStateException("flush first");
        return frame.get(4 * count + Objects.checkIndex(slot, count)) != 0;
    }
}
