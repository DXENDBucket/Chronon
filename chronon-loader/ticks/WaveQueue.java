package chronon.ticks;

import java.util.*;

/**
 * Experimental backing store for the private LevelChunkTicks queue, Java 21.
 * Entries and their total order must be immutable. One owner, like the original.
 * Only the operations used by Minecraft 1.21.1 are supported.
 */
public final class WaveQueue<E> extends AbstractQueue<E> {
    private static final int LIMIT=8192;
    private static final Object[] EMPTY={};
    private final Comparator<? super E> order;
    private Object[] buffer=EMPTY;
    private int consumed,used;
    private PriorityQueue<E> heap,spare;
    private boolean pinned;

    // Lab counters belong to the server thread, never consulted for dispatch.
    public static long completed,converted,replayed;

    public WaveQueue(Comparator<? super E> order) {
        this.order=Objects.requireNonNull(order);
    }

    @SuppressWarnings("unchecked")
    private E at(int i) { return (E)buffer[i]; }

    public int size() { return heap==null ? used-consumed : heap.size(); }

    public E peek() {
        return heap!=null ? heap.peek() : used==0 ? null : at(consumed);
    }

    public boolean offer(E e) {
        Objects.requireNonNull(e);
        if(heap!=null) return heap.offer(e);
        if(consumed!=0 || used==LIMIT || (used!=0 && order.compare(at(used-1),e)>=0))
            return materialize().offer(e);
        if(used==buffer.length) buffer=Arrays.copyOf(buffer,Math.max(8,used*2));
        buffer[used++]=e;
        return true;
    }

    public E poll() {
        if(heap!=null) {
            E result=heap.poll();
            if(!pinned && heap.isEmpty()) {
                spare=heap;
                heap=null;
            }
            return result;
        }
        if(used==0) return null;
        E result=at(consumed++);
        if(consumed==used) {
            completed+=used;
            Arrays.fill(buffer,0,used,null);
            consumed=used=0;
        }
        return result;
    }

    // Do not heapify the suffix. The JVM heap's INTERNAL order is observable
    // through NBT, copyArea and iterator.remove. Reconstruct the heap by the
    // identical sequence of offers then polls. No callbacks are replayed.
    private PriorityQueue<E> materialize() {
        if(heap!=null) return heap;
        PriorityQueue<E> q=spare!=null ? spare : new PriorityQueue<>(Math.max(used,11),order);
        spare=null;
        for(int i=0;i<used;i++) q.offer(at(i));
        for(int i=0;i<consumed;i++) if(q.poll()!=at(i)) throw new IllegalStateException("unstable comparator");
        if(used!=0) {
            converted++;
            replayed+=consumed;
        }
        Arrays.fill(buffer,0,used,null);
        consumed=used=0;
        return heap=q;
    }

    public Iterator<E> iterator() {
        // Empty iterators in save/removeIf never escape the enclosing method.
        if(size()==0) return Collections.emptyIterator();
        pinned=true;
        return materialize().iterator();
    }

    public Spliterator<E> spliterator() {
        // A lazy getAll() stream may be consumed after subsequent mutations.
        pinned=true;
        return materialize().spliterator();
    }
}
