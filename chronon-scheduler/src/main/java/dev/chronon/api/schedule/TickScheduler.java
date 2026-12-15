package dev.chronon.api.schedule;

import java.util.Arrays;
import java.util.Objects;

/**
 * A single-thread, explicitly driven clock for opt-in simulations. Call step()
 * once per logical tick, and flush() before a same-tick observer needs results.
 * Register producers before consumers. Timers and signals coalesce, so a task
 * must evaluate authoritative state, not count notifications.
 */
public final class TickScheduler implements AutoCloseable {
    /** No timer. A signal or manual wake can still schedule this task. */
    public static final long SLEEP = Long.MAX_VALUE;

    @FunctionalInterface
    public interface Task {
        /** Return an absolute tick strictly after now, or SLEEP. */
        long evaluate(long now);
    }

    private final Thread owner = Thread.currentThread();
    private long now;
    private long serial;
    private Handle current;
    private Handle first;
    private int registered;
    private boolean failed, closed;
    public enum QueueMode { HEAP, BUCKETS }

    // Each deadline in [now, now+63] has a unique slot. Far timers and
    // non-monotone inserts share the indexed heap, without later migration.
    private static final int SLOTS = Long.SIZE;
    private final Handle[] heads, tails;
    private long occupied;
    private int bucketSize;
    private Handle[] heap = new Handle[16];
    private int size;

    public TickScheduler() { this(0); }

    /** Restore the clock from an application-owned checkpoint. */
    public TickScheduler(long firstTick) {
        this(firstTick, QueueMode.BUCKETS);
    }

    public TickScheduler(long firstTick, QueueMode mode) {
        if (firstTick < 0 || firstTick == SLEEP) throw new IllegalArgumentException("invalid tick");
        now = firstTick;
        boolean buckets = Objects.requireNonNull(mode) == QueueMode.BUCKETS;
        heads = buckets ? new Handle[SLOTS] : null;
        tails = buckets ? new Handle[SLOTS] : null;
    }

    private void checkThread() {
        if (Thread.currentThread() != owner) throw new IllegalStateException("wrong scheduler thread");
    }

    private void check() {
        checkThread();
        if (closed || failed) throw new IllegalStateException("scheduler closed or failed");
    }

    public long now() { check(); return now; }
    public int registeredCount() { check(); return registered; }
    /** Includes future deadlines. A nonempty queue need not mean overdue work. */
    public int pendingCount() { check(); return size + bucketSize; }
    public long nextDeadline() {
        check();
        long best = size == 0 ? SLEEP : heap[0].due;
        if (occupied == 0) return best;
        int distance = Long.numberOfTrailingZeros(Long.rotateRight(occupied, (int)now));
        return Math.min(best, now + distance);
    }

    public Signal signal() { check(); return new Signal(); }

    public final class Signal {
        private Edge firstEdge;
        private Signal() {}

        /** Mark readers dirty in this tick. No task runs recursively here. */
        public void changed() {
            check();
            for (Edge edge=firstEdge; edge!=null; edge=edge.next)
                enqueueNow(edge.reader);
        }

        private TickScheduler clock() { return TickScheduler.this; }
    }

    private static final class Edge {
        final Signal source;
        final Handle reader;
        final Edge sibling;
        Edge prev, next;

        Edge(Signal source, Handle reader) {
            this.source = source;
            this.reader = reader;
            sibling = reader.inputs;
            reader.inputs = this;
            next = source.firstEdge;
            if (next != null) next.prev = this;
            source.firstEdge = this;
        }

        void unlink() {
            if (prev == null) source.firstEdge = next;
            else prev.next = next;
            if (next != null) next.prev = prev;
        }
    }

    /** A registration owns its timer and dependency edges. Close on removal. */
    public final class Handle implements AutoCloseable {
        private final long order;
        private Task task;
        private long due = SLEEP;
        private int index = -1;
        private Edge inputs;
        private Handle prev, next;
        private Handle earlier, later;

        private Handle(Task task) {
            order = Math.incrementExact(serial);
            serial = order;
            this.task = task;
            next = first;
            if (first != null) first.prev = this;
            first = this;
            registered++;
        }

        public void wake() {
            check();
            if (task == null) throw new IllegalStateException("removed task");
            enqueueNow(this);
        }

        @Override public void close() {
            checkThread();
            if (task == null) return;
            if (due != SLEEP) remove(this);
            for (Edge edge=inputs; edge!=null; edge=edge.sibling) edge.unlink();
            inputs = null;
            if (prev == null) first = next;
            else prev.next = next;
            if (next != null) next.prev = prev;
            prev = next = null;
            task = null;
            registered--;
        }
    }

    /**
     * Schedule an initial evaluation in this tick. Registration order breaks ties
     * and defines the allowed signal direction during evaluation.
     */
    public Handle register(Task task, Signal... inputs) {
        check();
        if (current != null) throw new IllegalStateException("register outside evaluation");
        Objects.requireNonNull(task);
        for (Signal input:inputs) {
            if (input.clock() != this) throw new IllegalArgumentException("signal belongs to a different clock");
        }
        Handle job = new Handle(task);
        for (Signal input:inputs) new Edge(input,job);
        enqueueNow(job);
        return job;
    }

    private void enqueueNow(Handle job) {
        if (current != null && current.order >= job.order)
            throw new IllegalStateException("back edge: register producers before consumers");
        if (job.due == now) return;
        schedule(job,now);
    }

    /** Drain all work due now, without advancing time. Returns completed callbacks. */
    public int flush() {
        check();
        if (current != null) throw new IllegalStateException("recursive flush");
        int count = 0;
        try {
            while ((current = ready()) != null) {
                remove(current);
                long due = current.task.evaluate(now);
                if (current.task != null && due != SLEEP) {
                    if (due <= now) throw new IllegalArgumentException("expected a future deadline");
                    schedule(current,due);
                }
                current = null;
                count++;
            }
            return count;
        } finally {
            // A callback may already have changed game state. Never retry or
            // continue a partially evaluated graph after an exception.
            if (current != null) {
                failed = true;
                current = null;
            }
        }
    }

    /** Finish this tick and move to the next one. Never skips a due deadline. */
    public int step() {
        check();
        if (now == SLEEP-1) throw new ArithmeticException("tick range exhausted");
        int count = flush();
        now++;
        return count;
    }

    @Override public void close() {
        checkThread();
        if (current != null) throw new IllegalStateException("close outside evaluation");
        if (closed) return;
        closed = true;
        Arrays.fill(heap,null);
        if (heads != null) {
            Arrays.fill(heads,null);
            Arrays.fill(tails,null);
        }
        occupied = 0;
        bucketSize = 0;
        size = 0;
        while (first != null) {
            first.index = -1;
            first.due = SLEEP;
            first.earlier = first.later = null;
            first.close();
        }
        heap = new Handle[0];
    }

    private static boolean before(Handle a, Handle b) {
        return a.due < b.due || (a.due == b.due && a.order < b.order);
    }

    private static int slot(long tick) { return (int)tick & (SLOTS - 1); }

    // Recheck both fronts after each callback: it can wake or cancel other jobs.
    private Handle ready() {
        Handle front = occupied == 0 ? null : heads[slot(now)];
        if (size != 0 && heap[0].due == now && (front == null || heap[0].order < front.order))
            return heap[0];
        return front;
    }

    private boolean link(Handle job, long due) {
        int i = slot(due);
        if (heads[i] == null) {
            heads[i] = tails[i] = job;
            occupied |= 1L << i;
        } else if (job.order > tails[i].order) {
            job.earlier = tails[i];
            tails[i].later = job;
            tails[i] = job;
        } else if (job.order < heads[i].order) {
            job.later = heads[i];
            heads[i].earlier = job;
            heads[i] = job;
        } else {
            return false; // Never scan a long list to insert in the middle.
        }
        bucketSize++;
        return true;
    }

    private void unlink(Handle job) {
        int i = slot(job.due);
        if (job.earlier == null) heads[i] = job.later;
        else job.earlier.later = job.later;
        if (job.later == null) tails[i] = job.earlier;
        else job.later.earlier = job.earlier;
        job.earlier = job.later = null;
        if (heads[i] == null) occupied &= ~(1L << i);
        bucketSize--;
    }

    private void put(int i, Handle job) {
        heap[i] = job;
        job.index = i;
    }

    // Wake replaces an existing deadline. No stale timers in either queue.
    private void schedule(Handle job,long due) {
        if (heads != null) {
            if (job.due != SLEEP) remove(job);
            if (due - now < SLOTS && link(job,due)) {
                job.due = due;
                return;
            }
        }
        job.due = due;
        int i = job.index;
        if (i < 0) {
            if (size == heap.length) heap = Arrays.copyOf(heap, Math.multiplyExact(size,2));
            i = size++;
        }
        up(i,job);
    }

    private void up(int i, Handle job) {
        while (i>0) {
            int p=(i-1)>>>1;
            if (!before(job,heap[p])) break;
            put(i,heap[p]);
            i=p;
        }
        put(i,job);
    }

    private void remove(Handle job) {
        int i = job.index;
        if (i < 0) {
            unlink(job);
            job.due = SLEEP;
            return;
        }
        job.index = -1;
        job.due = SLEEP;
        Handle last = heap[--size];
        heap[size] = null;
        if (i == size) return;
        if (i > 0 && before(last,heap[(i-1)>>>1])) {
            up(i,last);
            return;
        }
        while (i < size/2) {
            int child=2*i+1;
            if (child+1 < size && before(heap[child+1],heap[child])) child++;
            if (!before(heap[child],last)) break;
            put(i,heap[child]);
            i=child;
        }
        put(i,last);
    }
}
