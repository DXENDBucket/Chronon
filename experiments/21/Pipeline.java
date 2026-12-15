package research.deadlines;

import com.sun.management.ThreadMXBean;
import java.io.*;
import java.nio.ByteBuffer;
import java.nio.file.Path;
import java.util.*;
import java.util.concurrent.*;
import net.minecraft.nbt.*;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.chunk.storage.*;

/** Private replay only. One immutable input per coordinate, no concurrent world access. */
final class Pipeline implements AutoCloseable {
    record Input(int row, long due, ChunkPos pos, CompoundTag tag) {}
    static final class Job {
        final Input input;
        final int seq;
        long request, begin, ready, commit, leave, done, worker;
        int length, capacity;
        ByteBuffer buffer;
        boolean complete;
        Future<?> encoded, result;
        Job(Input input, int seq) { this.input=input; this.seq=seq; }
    }

    // Only the writer thread touches the file. getChunkDataOutputStream creates a
    // fresh stream using the fixed RegionFileVersion; close calls this override.
    static final class Output extends RegionFile {
        final ThreadLocal<Job> current=new ThreadLocal<>();
        final boolean direct;
        final int fail;
        int next;
        Throwable error;

        Output(Path path, boolean sync, boolean direct, int fail) throws IOException {
            super(new RegionStorageInfo("world",Level.OVERWORLD,"chunk"),path,path.getParent(),sync);
            this.direct=direct;
            this.fail=fail;
        }

        void encode(Job job) throws IOException {
            job.worker=Thread.currentThread().threadId();
            job.begin=System.nanoTime();
            current.set(job);
            try (var stream=getChunkDataOutputStream(job.input.pos())) {
                NbtIo.write(job.input.tag(),stream);
                if (fail==1 && job.seq==3) throw new IOException("encode test");
                job.complete=true;
            } finally {
                current.remove();
            }
            if (job.ready==0) throw new IOException("missing encoded data");
        }

        @Override protected void write(ChunkPos pos,ByteBuffer buf) throws IOException {
            Job job=current.get();
            if (job==null || !pos.equals(job.input.pos()) || job.ready!=0 ||
                buf.getInt(0)!=buf.remaining()-4 || buf.get(4)!=2)
                throw new IOException("unexpected buffer");
            if (!job.complete) return; // Never commit a stream closed by a failed NBT write.
            job.buffer=buf;
            job.length=buf.remaining()-5;
            job.capacity=buf.capacity();
            job.ready=System.nanoTime();
            if (direct) commit(job);
        }

        private void commit(Job job) throws IOException {
            if (job.seq!=next || job.buffer==null) throw new IOException("order");
            if (fail==2 && job.seq==3) throw new IOException("commit test");
            job.commit=System.nanoTime();
            super.write(job.input.pos(),job.buffer);
            job.leave=System.nanoTime();
            next++;
        }

        void consume(Job job) throws Exception {
            try {
                // Await even discarded work so no encoder outlives a failed run.
                if (!direct) job.encoded.get();
                if (error!=null) throw new IOException("earlier failure",error);
                if (direct) encode(job);
                else commit(job);
                job.done=System.nanoTime();
            } catch (Exception | Error ex) {
                if (error==null) error=ex;
                throw ex;
            } finally {
                job.buffer=null;
            }
        }
    }

    static final ThreadMXBean bean=(ThreadMXBean)java.lang.management.ManagementFactory.getThreadMXBean();
    final List<Thread> threads=new ArrayList<>();
    final ThreadPoolExecutor writer=pool(1);
    final ThreadPoolExecutor encoders;
    final int count;

    Pipeline(int count) {
        this.count=count;
        encoders=count==0 ? null : pool(count);
        threads.add(Thread.currentThread());
    }

    ThreadPoolExecutor pool(int n) {
        var pool=new ThreadPoolExecutor(n,n,0,TimeUnit.SECONDS,new LinkedBlockingQueue<>(),task->{
            Thread thread=new Thread(task,"Replay21-"+threads.size());
            threads.add(thread);
            return thread;
        });
        pool.prestartAllCoreThreads();
        return pool;
    }

    long cpu() {
        long sum=0;
        for (var t:threads) sum+=bean.getThreadCpuTime(t.threadId());
        return sum;
    }

    long alloc() {
        long sum=0;
        for (var t:threads) sum+=bean.getThreadAllocatedBytes(t.threadId());
        return sum;
    }

    Job submit(Output out,Input input,int seq) {
        Job job=new Job(input,seq);
        job.request=System.nanoTime();
        if (encoders!=null) job.encoded=encoders.submit(()->{ out.encode(job); return null; });
        job.result=writer.submit(()->{ out.consume(job); return null; });
        return job;
    }

    @Override public void close() {
        if (encoders!=null) encoders.close();
        writer.close();
    }
}
