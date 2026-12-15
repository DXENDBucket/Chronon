package example.press;

import dev.chronon.api.schedule.TickScheduler;
import java.util.Objects;

/** One unit of input becomes one output after eight powered intervals.
 * Commands at t affect [t,t+1). No offline progress while unloaded.
 */
public final class TimedPress implements AutoCloseable {
    public static final int DURATION = 8;
    public record State(int queued, long produced, int remaining, boolean powered) {
        public State {
            if (queued < 0 || produced < 0 || remaining < 1 || remaining > DURATION
                    || (queued == 0 && remaining != DURATION))
                throw new IllegalArgumentException("invalid press state");
        }
    }

    private final TickScheduler clock;
    private final TickScheduler.Signal input;
    private final TickScheduler.Handle handle;
    public final TickScheduler.Signal completed;
    private int queued, remaining;
    private long produced, last;
    private boolean powered, running, closed;

    public TimedPress(TickScheduler clock) {
        this(clock, new State(0, 0, DURATION, true));
    }

    public TimedPress(TickScheduler clock, State saved) {
        this.clock = Objects.requireNonNull(clock);
        queued = saved.queued();
        produced = saved.produced();
        remaining = saved.remaining();
        powered = saved.powered();
        input = clock.signal();
        completed = clock.signal();
        handle = clock.register(this::evaluate, input);
    }

    private void checkOpen() {
        clock.now(); // also checks the owner thread before mutation
        if (closed) throw new IllegalStateException("press unloaded");
    }

    public void insert() {
        acceptOne();
        input.changed();
    }

    private void acceptOne() {
        checkOpen();
        queued = Math.incrementExact(queued);
    }

    /**
     * An input window with no intervening observers. Call insert only after
     * event decisions. Split the window at reads or observable callbacks.
     */
    public static final class Inputs {
        private final TimedPress[] presses;
        private final TickScheduler.SignalBatch batch;
        private final int[] accepted;

        public Inputs(TickScheduler clock, TimedPress[] presses) {
            this.presses = presses.clone();
            var signals = new TickScheduler.Signal[presses.length];
            for (int i=0; i<presses.length; i++) signals[i] = this.presses[i].input;
            batch = clock.signalBatch(signals);
            accepted = new int[presses.length];
        }

        /** Every occurrence adds one item, including duplicate IDs. */
        public void insert(int[] ids, int offset, int length) {
            batch.checkAccess();
            Objects.checkFromIndexSize(offset, length, ids.length);
            int end = offset + length;
            for (int i=offset; i<end; i++) Objects.checkIndex(ids[i], presses.length);
            while (offset<end) {
                int count = 0;
                try {
                    while (offset<end && count<accepted.length) {
                        int id = ids[offset++];
                        presses[id].acceptOne();
                        accepted[count++] = id;
                    }
                } finally {
                    // If a later press rejects an item, keep earlier writes visible.
                    if (count != 0) batch.changed(accepted, 0, count);
                }
            }
        }
    }

    public void setPowered(boolean value) {
        checkOpen();
        if (powered == value) return;
        powered = value;
        input.changed();
    }

    private int remainingAt(long t) {
        return running ? Math.toIntExact(remaining - (t - last)) : remaining;
    }

    private long evaluate(long t) {
        remaining = remainingAt(t);
        last = t;
        if (remaining == 0) {
            produced = Math.incrementExact(produced);
            queued--;
            remaining = DURATION;
            completed.changed();
        }
        running = powered && queued > 0;
        return running ? Math.addExact(t, remaining) : TickScheduler.SLEEP;
    }

    /** External read/save boundary. Never call recursively from a scheduled task. */
    public State snapshot() {
        checkOpen();
        clock.flush();
        return new State(queued, produced, remainingAt(clock.now()), powered);
    }

    /** For downstream tasks registered after this press. */
    public long produced() {
        checkOpen();
        return produced;
    }

    // Compare at a completed tick boundary without allocating a State per machine.
    boolean matches(long t, int count, long total, int left, boolean power) {
        return queued == count && produced == total && remainingAt(t) == left
                && powered == power && running == (power && count > 0);
    }

    @Override public void close() {
        handle.close();
        closed = true;
    }
}
