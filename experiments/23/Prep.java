package research.deadlines;

import java.io.*;
import java.nio.ByteBuffer;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;
import net.minecraft.nbt.*;
import net.minecraft.util.profiling.jfr.JvmProfiler;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.chunk.storage.*;
import research.deadlines.mixin.FileAccess;

/** Private, controlled tags only. IOWorker still owns all futures, reads, merges and commits. */
public final class Prep {
    static final int LIMIT=48;
    static final ArrayBlockingQueue<Slot> free=new ArrayBlockingQueue<>(LIMIT);
    static final Map<Key,Job> active=new ConcurrentHashMap<>();
    // Keep each configuration warm. Only the selected pool receives work.
    static final class Pool {
        final List<Thread> threads=new CopyOnWriteArrayList<>();
        final ExecutorService service;
        Pool(int n) {
            service=Executors.newFixedThreadPool(n,r->{
                var thread=new Thread(r,"Chronon23-deflate-"+n+"-"+threads.size());
                thread.setDaemon(true);
                threads.add(thread);
                return thread;
            });
        }
        long usage(boolean cpu) {
            long value=0;
            for (Thread t:threads) {
                long n=cpu ? Save15.bean.getThreadCpuTime(t.threadId()) : Save15.bean.getThreadAllocatedBytes(t.threadId());
                if (n<0) throw new AssertionError("worker counters unavailable");
                value+=n;
            }
            return value;
        }
    }
    static final Pool[] pools={null,new Pool(1),new Pool(2)};
    static int mode;
    static volatile boolean enabled,testing;
    static final AtomicLong offered=new AtomicLong(), used=new AtomicLong(), full=new AtomicLong(),
        oversized=new AtomicLong(), invalid=new AtomicLong(), merged=new AtomicLong(), rejected=new AtomicLong(),
        snapshot=new AtomicLong(), validate=new AtomicLong(), encode=new AtomicLong(), waitNs=new AtomicLong(),
        bytes=new AtomicLong(), packed=new AtomicLong(), high=new AtomicLong(), queue=new AtomicLong();
    static final AtomicLong[] counters={offered,used,full,oversized,invalid,merged,rejected,
        snapshot,validate,encode,waitNs,bytes,packed,high,queue};
    static long startCpu,startAlloc;
    static final StringBuilder log=new StringBuilder("phase,size,threads,offered,used,full,oversized,invalid,merged,rejected,snapshot,validate,encode,wait,bytes,packed,high,queue,cpu,alloc\n");

    record Key(RegionFileStorage storage,ChunkPos pos) {}

    // Fixed backing arrays. In check mode compare the current serialization without a second copy.
    static final class Buffer extends OutputStream {
        final byte[] data;
        int n;
        boolean checking;
        Buffer(int size) { data=new byte[size]; }
        @Override public void write(int b) throws IOException {
            if (n==data.length || checking && data[n]!=(byte)b) throw new IOException("capacity or drift");
            if (!checking) data[n]=(byte)b;
            n++;
        }
        @Override public void write(byte[] b,int off,int len) throws IOException {
            if (len>data.length-n || checking && !Arrays.equals(data,n,n+len,b,off,off+len))
                throw new IOException("capacity or drift");
            if (!checking) System.arraycopy(b,off,data,n,len);
            n+=len;
        }
    }

    static final class Slot {
        final Buffer raw=new Buffer(256*1024);
        final Buffer out=new Buffer(32*1024);
    }

    static final class Job {
        final Slot slot;
        final CompoundTag tag;
        final int size;
        long queued;
        final CompletableFuture<Boolean> ready=new CompletableFuture<>();
        Job(Slot slot,CompoundTag tag) {
            this.slot=slot;
            this.tag=tag;
            size=slot.raw.n;
        }

        void compress() {
            long start=System.nanoTime();
            queue.addAndGet(start-queued);
            boolean ok=false;
            try {
                slot.out.n=5;
                try (var stream=RegionFileVersion.VERSION_DEFLATE.wrap(slot.out)) {
                    stream.write(slot.raw.data,0,size);
                }
                ok=true;
            } catch (IOException | RuntimeException ex) {
                // Speculative result only. Host will serialize again.
            } finally {
                encode.addAndGet(System.nanoTime()-start);
                ready.complete(ok);
            }
        }

        void release() {
            ready.whenComplete((ok,ex)->free.add(slot));
        }
    }

    public static void offer(RegionFileStorage storage,ChunkPos pos,CompoundTag tag,CompletableFuture<Void> result) {
        if (!enabled || !testing && (pos.x<192 || pos.x>=224 || pos.z<200 || pos.z>=216)) return;
        Key key=new Key(storage,pos);
        // Only one cleanup callback per internal pending result, even on overwrites.
        if (active.containsKey(key)) {
            merged.incrementAndGet();
            return;
        }
        if (tag==null) return;
        // Coordinates alone also match unrelated mailboxes in the same region.
        if (!testing && !Save15.byTag.containsKey(tag)) return;
        offered.incrementAndGet();
        Slot slot=free.poll();
        if (slot==null) {
            full.incrementAndGet();
            return;
        }
        high.accumulateAndGet(LIMIT-free.size(),Math::max);
        long start=System.nanoTime();
        slot.raw.n=0;
        slot.raw.checking=false;
        try {
            NbtIo.write(tag,new DataOutputStream(slot.raw));
        } catch (IOException | RuntimeException ex) {
            oversized.incrementAndGet();
            free.add(slot);
            return;
        } finally {
            snapshot.addAndGet(System.nanoTime()-start);
        }
        Job job=new Job(slot,tag);
        bytes.addAndGet(job.size);
        active.put(key,job);
        // The internal pending result cannot be cancelled by the external caller.
        result.whenComplete((v,ex)->{
            if (active.remove(key,job)) job.release();
        });
        try {
            job.queued=System.nanoTime();
            pools[mode].service.execute(job::compress);
        } catch (RejectedExecutionException ex) {
            job.ready.complete(false);
        }
    }

    static boolean valid(Job job,CompoundTag tag) {
        long start=System.nanoTime();
        try {
            Buffer raw=job.slot.raw;
            raw.checking=true;
            raw.n=0;
            NbtIo.write(tag,new DataOutputStream(raw));
            return raw.n==job.size;
        } catch (IOException | RuntimeException ex) {
            return false;
        } finally {
            validate.addAndGet(System.nanoTime()-start);
        }
    }

    public static DataOutputStream stream(RegionFileStorage storage,RegionFile file,ChunkPos pos,CompoundTag tag)
            throws IOException {
        Job job=enabled ? active.get(new Key(storage,pos)) : null;
        if (job!=null) {
            long start=System.nanoTime();
            boolean ok=job.ready.join();
            waitNs.addAndGet(System.nanoTime()-start);
            if (!ok) rejected.incrementAndGet();
            else if (job.tag!=tag || ((FileAccess)file).chrononVersion()!=RegionFileVersion.VERSION_DEFLATE ||
                     !valid(job,tag)) invalid.incrementAndGet();
            else return new Prepared(storage,file,pos,job.slot.out);
        }
        return file.getChunkDataOutputStream(pos);
    }

    public static final class Prepared extends DataOutputStream {
        private final RegionFileStorage storage;
        private final RegionFile file;
        private final ChunkPos pos;
        private final Buffer buffer;
        Prepared(RegionFileStorage storage,RegionFile file,ChunkPos pos,Buffer buffer) {
            super(OutputStream.nullOutputStream());
            this.storage=storage;
            this.file=file;
            this.pos=pos;
            this.buffer=buffer;
        }
        @Override public void close() throws IOException {
            var buf=ByteBuffer.wrap(buffer.data,0,buffer.n);
            buf.putInt(0,buffer.n-4);
            buf.put(4,(byte)2);
            JvmProfiler.INSTANCE.onRegionFileWrite(storage.info(),pos,RegionFileVersion.VERSION_DEFLATE,buffer.n-4);
            ((FileAccess)file).chrononWrite(pos,buf);
            used.incrementAndGet();
            packed.addAndGet(buffer.n-5);
        }
    }

    static void init() {
        for (int i=0;i<LIMIT;i++) free.add(new Slot());
    }

    static long usage(boolean cpu) {
        return mode==0 ? 0 : pools[mode].usage(cpu);
    }

    static void reset(int n) {
        mode=n;
        if (!active.isEmpty() || free.size()!=LIMIT) throw new AssertionError("live slots");
        for (var counter:counters) counter.set(0);
        startCpu=usage(true);
        startAlloc=usage(false);
        enabled=n!=0;
    }

    static void finish(int phase,int size) throws IOException {
        if (!active.isEmpty() || free.size()!=LIMIT) throw new AssertionError("leaked slots");
        log.append(phase+","+size+","+mode);
        for (var counter:counters) log.append(",").append(counter.get());
        log.append(","+(usage(true)-startCpu)+","+(usage(false)-startAlloc)+"\n");
        java.nio.file.Files.writeString(java.nio.file.Path.of("prep.csv"),log);
        enabled=false;
    }
}
