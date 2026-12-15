package research.deadlines;

import java.io.IOException;
import java.util.Arrays;
import java.util.Random;

/** Direct / stable counting partition / identical direct. Forks 3..5 run only direct. */
final class LayoutRun extends DeadlineRun {
    private static final int SHIFT = 12;
    private final boolean mixed = Integer.getInteger("chronon.deadlines", -1) < 3;
    private final int[] cursor = new int[(N + (1 << SHIFT) - 1) >>> SHIFT];
    private final Switching.Frame staged = new Switching.Frame(DENSE + 20, 20);
    private final Wheel[] wheels = {new Wheel(N), new Wheel(N), new Wheel(N)};

    LayoutRun(boolean trace) throws IOException {
        super(trace);
    }

    Wheel wheel() {
        return wheels[path];
    }

    // Each ID belongs to one bucket. Preserve relative order within the bucket,
    // including multiple writes to the same machine before the observation point.
    Switching.Frame partition(Switching.Frame f, int k) {
        Arrays.fill(cursor, 0);
        for (int j = 0; j < k; j++) cursor[f.ids[j] >>> SHIFT]++;
        int pos = 0;
        for (int b = 0; b < cursor.length; b++) {
            int size = cursor[b];
            cursor[b] = pos;
            pos += size;
        }
        for (int j = 0; j < k; j++) {
            int id = f.ids[j];
            int dest = cursor[id >>> SHIFT]++;
            staged.ids[dest] = id;
            staged.commands[dest] = f.commands[j];
        }
        return staged;
    }

    @Override void apply(Switching.Frame f) {
        int k = writes();
        if (mixed && path == 1 && dense) f = partition(f, k);
        wheel().step(w, f, k);
    }

    public static void main(String[] args) throws IOException {
        LayoutRun test = new LayoutRun(true);
        Random rng = new Random(14001);
        int[] boundary = {0, 4095, 4096, 8191, 8192, N - 1};
        int[] commands = {0, Switching.CANCEL, 1, 8, 70, 127};
        int size = DENSE + 20;
        Switching.Frame f = new Switching.Frame(size, 20);
        for (int t = 0; t < 512; t++) {
            int k = t >= 385 ? 0 : size;
            for (int i = 0; i < k; i++) {
                f.ids[i] = i % 5 == 0 ? boundary[rng.nextInt(boundary.length)] : rng.nextInt(N);
                f.commands[i] = commands[rng.nextInt(commands.length)];
            }
            Switching.Frame sorted = test.partition(f, k);
            Switching a = test.worlds[0], b = test.worlds[1];
            test.wheels[0].step(a, f, k);
            test.wheels[1].step(b, sorted, k);
            if (a.calls != b.calls || a.completed != b.completed || a.cancelled != b.cancelled ||
                !Arrays.equals(a.trace, 0, a.calls, b.trace, 0, b.calls) ||
                !Arrays.equals(a.value, b.value) || !Arrays.equals(a.due, b.due)) {
                throw new AssertionError("duplicate or boundary at tick " + t);
            }
            test.wheels[1].check(b, test.wheels[0].pending, test.wheels[0].next(a.tick));
        }
        if (test.wheels[0].pending != 0) throw new AssertionError("unfinished");
        test.close();
        System.out.println("Duplicate and bucket boundary checks OK");
    }
}
