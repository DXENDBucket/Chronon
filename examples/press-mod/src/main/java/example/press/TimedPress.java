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
        checkOpen();
        queued = Math.incrementExact(queued);
        input.changed();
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
