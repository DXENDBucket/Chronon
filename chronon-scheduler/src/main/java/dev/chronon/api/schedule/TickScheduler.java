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
    public enum QueueMode { HEAP, BUCKETS, BITMAP }

    private static final int MARKED = -2;
    private ReadyIndex readyIndex;

    /**
     * Only for same-tick inserts between a bucket's ends. A set bit in level
     * k+1 denotes a nonempty word in level k. Find the lowest registration
     * without scanning sleeping jobs, even after cancellation or re-waking.
     */
    private static final class ReadyIndex {
        Handle[] ranks = new Handle[64];
        long[][] bits = {new long[1]};
        int used, count;

        void append(Handle job, int live) {
            if (used == ranks.length) rebuild(live);
            job.order = used;
            ranks[used++] = job;
        }

        // Only called at registration, outside evaluation. Holes are never
        // handed directly to new jobs: that would change tie-breaking order.
        private void rebuild(int live) {
            if (live > ranks.length / 2) {
                ranks = Arrays.copyOf(ranks, Math.multiplyExact(ranks.length,2));
                int levels = (Integer.numberOfTrailingZeros(ranks.length)+5)/6;
                bits = new long[levels][];
                int words = ranks.length;
                for (int i=0; i<levels; i++) {
                    words = (words+63) >>> 6;
                    bits[i] = new long[words];
                }
            } else {
                for (long[] layer:bits) Arrays.fill(layer,0);
            }
            count = 0;
            int out = 0;
            for (int i=0; i<used; i++) {
                Handle h = ranks[i];
                if (h == null) continue;
                ranks[out] = h;
                h.order = out++;
                if (h.index == MARKED) add(h);
            }
            Arrays.fill(ranks,out,used,null);
            used = out;
        }

        void add(Handle job) {
            int bit = (int)job.order;
            job.index = MARKED;
            count++;
            for (long[] layer:bits) {
                int word = bit >>> 6;
                long old = layer[word];
                layer[word] = old | (1L << bit);
                if (old != 0) break;
                bit = word;
            }
        }

        void remove(Handle job) {
            int bit = (int)job.order;
            job.index = -1;
            count--;
            for (long[] layer:bits) {
                int word = bit >>> 6;
                layer[word] &= ~(1L << bit);
                if (layer[word] != 0) break;
                bit = word;
            }
        }

        Handle front() {
            int i = 0;
            for (int k=bits.length-1; k>=0; k--)
                i = (i << 6) + Long.numberOfTrailingZeros(bits[k][i]);
            return ranks[i];
        }
    }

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
        boolean buckets = Objects.requireNonNull(mode) != QueueMode.HEAP;
        if (mode == QueueMode.BITMAP) readyIndex = new ReadyIndex();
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
    public int pendingCount() {
        check();
        return size + bucketSize + (readyIndex == null ? 0 : readyIndex.count);
    }
    public long nextDeadline() {
        check();
        if (readyIndex != null && readyIndex.count != 0) return now;
        long best = size == 0 ? SLEEP : heap[0].due;
        if (occupied == 0) return best;
        int distance = Long.numberOfTrailingZeros(Long.rotateRight(occupied, (int)now));
        return Math.min(best, now + distance);
    }

    public Signal signal() { check(); return new Signal(); }

    /**
     * Bind stable, caller-owned IDs (array indices) to signals. Prefer IDs in
     * registration order. Rebuild the table when a signal is replaced.
     */
    public SignalBatch signalBatch(Signal... signals) {
        check();
        Signal[] table = signals.clone();
        for (Signal s : table) {
            if (s.clock() != this) throw new IllegalArgumentException("signal belongs to a different clock");
        }
        return new SignalBatch(table);
    }

    /** Reusable on the owner thread. Only notifications may be coalesced. */
    public final class SignalBatch {
        private final Signal[] table;
        private final long[] words;

        private SignalBatch(Signal[] table) {
            this.table = table;
            words = new long[(int)((table.length + 63L) >>> 6)];
        }

        public void changed(int[] ids) { changed(ids, 0, ids.length); }

        /** Check the thread and evaluation boundary before changing application state. */
        public void checkAccess() {
            check();
            if (current != null) throw new IllegalStateException("batch outside evaluation");
        }

        /**
         * Notify the current subscribers of successfully applied changes. No
         * callback runs here. Submit before any observer, flush, step or change
         * of subscriptions. Invalid slices or IDs queue nothing.
         */
        public void changed(int[] ids, int offset, int length) {
            checkAccess();
            Objects.checkFromIndexSize(offset, length, ids.length);
            int end = offset + length;
            for (int i=offset; i<end; i++) Objects.checkIndex(ids[i], table.length);
            if (length <= words.length) {
                // Sparse batches: duplicate wakes already coalesce in enqueueNow.
                for (int i=offset; i<end; i++) table[ids[i]].changed();
                return;
            }
            for (int i=offset; i<end; i++) {
                int id = ids[i];
                words[id >>> 6] |= 1L << id;
            }
            for (int w=0; w<words.length; w++) {
                long mask = words[w];
                if (mask == 0) continue;
                words[w] = 0;
                while (mask != 0) {
                    int id = (w << 6) + Long.numberOfTrailingZeros(mask);
                    table[id].changed();
                    mask &= mask - 1;
                }
            }
        }
    }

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
        private long order;
        private Task task;
        private long due = SLEEP;
        private int index = -1;
        private Edge inputs;
        private Handle prev, next;
        private Handle earlier, later;

        private Handle(Task task) {
            if (readyIndex == null) {
                order = Math.incrementExact(serial);
                serial = order;
            } else {
                readyIndex.append(this, registered);
            }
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
            if (readyIndex != null) readyIndex.ranks[(int)order] = null;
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
        readyIndex = null;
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

    // Recheck all fronts after each callback: it can wake or cancel other jobs.
    private Handle ready() {
        Handle front = occupied == 0 ? null : heads[slot(now)];
        if (readyIndex != null && readyIndex.count != 0) {
            Handle marked = readyIndex.front();
            if (front == null || marked.order < front.order) front = marked;
        }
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
            if (due == now && readyIndex != null) {
                readyIndex.add(job);
                job.due = now;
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
            if (i == MARKED) readyIndex.remove(job);
            else unlink(job);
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
