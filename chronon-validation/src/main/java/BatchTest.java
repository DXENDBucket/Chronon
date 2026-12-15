import chronon.bridge.BatchBridge;
import chronon.bridge.BatchBridge.Backend;
import java.util.Random;
import java.util.concurrent.atomic.AtomicReference;

/** Compare every output position against a rectangle-pair oracle, in Java and JNI. */
public final class BatchTest {
    record Rect(int x0, int z0, int x1, int z1) {
        boolean touches(Rect b) {
            return x0 <= b.x1 && b.x0 <= x1 && z0 <= b.z1 && b.z0 <= z1;
        }
        double pos(int cell) { return 4.0 * cell - 32; }
        void add(BatchBridge batch, boolean sensor) {
            if (sensor) batch.sensor(pos(x0), pos(z0), pos(x1), pos(z1));
            else batch.change(pos(x0), pos(z0), pos(x1), pos(z1));
        }
    }

    private static Rect next(Random r) {
        int x = r.nextInt(32), z = r.nextInt(32);
        return new Rect(x, z, Math.min(31, x + r.nextInt(4)), Math.min(31, z + r.nextInt(4)));
    }

    private static void fails(Class<? extends Throwable> type, Runnable action) {
        try { action.run(); }
        catch (Throwable error) {
            if (type.isInstance(error)) return;
            throw new AssertionError(error);
        }
        throw new AssertionError("accepted invalid input");
    }

    public static void main(String[] args) throws InterruptedException {
        Backend[] modes = args.length == 0 ? new Backend[]{Backend.JAVA} : Backend.values();
        for (Backend mode : modes) {
            new BatchBridge(0, 0, mode).flush();
            BatchBridge one = new BatchBridge(1, 1, mode);
            fails(IllegalStateException.class, one::flush);
            fails(IllegalArgumentException.class, () -> one.sensor(-33, 0, 0, 0));
            fails(IllegalArgumentException.class, () -> one.sensor(0, 0, 96, 0));
            fails(IllegalArgumentException.class, () -> one.sensor(0, 0, Double.NaN, 0));
            fails(IllegalArgumentException.class, () -> one.sensor(2, 0, 1, 0));
            one.sensor(-32, -32, 95.9, 95.9);
            one.change(95, 95, 95, 95);
            fails(IllegalStateException.class, () -> one.dirty(0));
            fails(IllegalStateException.class, () -> one.change(1, 2, 3, 4));
            one.flush();
            if (!one.dirty(0)) throw new AssertionError("last bit");
            one.flush();
            if (one.dirty(0)) throw new AssertionError("stale writes");
            fails(IndexOutOfBoundsException.class, () -> one.dirty(1));
            AtomicReference<Throwable> thrown = new AtomicReference<>();
            Thread other = new Thread(() -> {
                try { one.flush(); }
                catch (Throwable error) { thrown.set(error); }
            });
            other.start();
            other.join();
            if (!(thrown.get() instanceof IllegalStateException)) throw new AssertionError("thread ownership");

            Random r = new Random(100);
            Rect[] sensors = new Rect[257];
            BatchBridge batch = new BatchBridge(sensors.length, 64, mode);
            for (int i = 0; i < sensors.length; i++) {
                sensors[i] = next(r);
                sensors[i].add(batch, true);
            }
            int hits = 0;
            for (int t = 0; t < 1000; t++) {
                Rect[] writes = new Rect[r.nextInt(65)];
                for (int j = 0; j < writes.length; j++) {
                    writes[j] = next(r);
                    writes[j].add(batch, false);
                }
                batch.flush();
                for (int i = 0; i < sensors.length; i++) {
                    boolean expected = false;
                    for (Rect write : writes) if (write.touches(sensors[i])) {
                        expected = true;
                        break;
                    }
                    if (batch.dirty(i) != expected)
                        throw new AssertionError(mode + " tick=" + t + " slot=" + i);
                    if (expected) hits++;
                }
            }
            System.out.printf("%s slots=257000 dirty=%d mismatches=0%n", mode, hits);
        }
    }
}
