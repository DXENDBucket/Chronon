package chronon.live;

import java.util.*;
import java.util.concurrent.ConcurrentLinkedQueue;

/** Experiment-only queue for the private ChunkMap unload callbacks on the pinned host. */
public final class Callbacks<E> extends AbstractQueue<E> {
    private final ArrayDeque<E> fifo = new ArrayDeque<>();
    public static Queue<Runnable> select(ConcurrentLinkedQueue<Runnable> original) {
        if (!original.isEmpty()) throw new IllegalArgumentException("must install at construction");
        return Boolean.getBoolean("array322") ? new Callbacks<>() : original;
    }
    public synchronized boolean offer(E item) { return fifo.offer(item); }
    public synchronized E poll() { return fifo.poll(); }
    public synchronized E peek() { return fifo.peek(); }
    public synchronized int size() { return fifo.size(); }
    public synchronized boolean isEmpty() { return fifo.isEmpty(); }
    public synchronized Iterator<E> iterator() { return List.copyOf(fifo).iterator(); }
}
