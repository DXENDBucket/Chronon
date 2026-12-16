import java.io.*;
import java.nio.*;
import java.nio.channels.FileChannel;
import java.nio.file.*;
import java.util.concurrent.*;
import java.util.concurrent.locks.LockSupport;
import java.util.zip.*;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.NbtIo;
import static java.nio.file.StandardOpenOption.*;

/** Isolated ordered writer. File-facing input may arrive while a prior batch is still draining. */
public final class Release34 {
    static final int BATCH=40, TICKS=12, N=BATCH*TICKS;
    static final long PERIOD=Sync32.PERIOD;
    static final StringBuilder files=new StringBuilder("arm,"+Sync32.Sample.COLUMNS+"\n");
    static final StringBuilder region=new StringBuilder("window,index,release,begin,packed,data,end\n");
    static final StringBuilder windows=new StringBuilder(
        "window,arm,setup,ready,anchor,joined,padded,forced,closed,verified,padding,heap,gc_count,gc_ms\n");
    static final StringBuilder batches=new StringBuilder("window,tick,cpu,alloc,wait_ns,wait_cpu,level_wait,level_wait_cpu\n");

    static long now() { return Sync32.now(); }
    static long cpu() { return Sync32.THREADS.getCurrentThreadCpuTime(); }
    static long alloc() { return Sync32.THREADS.getCurrentThreadAllocatedBytes(); }

    static void await(long due) {
        long left;
        while ((left=due-now())>0) {
            if (left>18_000_000L) LockSupport.parkNanos(left-16_000_000L);
            else Thread.onSpinWait();
        }
    }

    // Same initial capacity and framing as the local 1.21.1 RegionFile.ChunkBuffer.
    static final class Chunk extends ByteArrayOutputStream {
        Chunk() { super(8096); }
        ByteBuffer pack(CompoundTag tag) throws IOException {
            count=5;
            try (var out=new DataOutputStream(new BufferedOutputStream(new DeflaterOutputStream(this)))) {
                NbtIo.write(tag,out);
            }
            var b=ByteBuffer.wrap(buf,0,count);
            b.putInt(0,count-4);
            b.put(4,(byte)2);
            return b;
        }
    }

    static final class Input {
        final Duet33.Entry[] entries;
        final CompoundTag[] tags=new CompoundTag[N];
        final long[] requests=new long[N],level=new long[TICKS];
        Input(Path fixture) throws IOException {
            entries=Duet33.load(fixture);
            try (var stream=new DataInputStream(new BufferedInputStream(Files.newInputStream(fixture.resolve("times"))))) {
                for (int t=0;t<TICKS;t++) {
                    level[t]=stream.readLong();
                    for (int i=t*BATCH;i<(t+1)*BATCH;i++) requests[i]=stream.readLong();
                }
                if (stream.read()!=-1) throw new IOException("extra releases");
            }
            for (int i=0;i<N;i++) {
                var b=entries[i].payload();
                try (var in=new DataInputStream(new InflaterInputStream(new ByteArrayInputStream(b.array(),5,b.limit()-5)))) {
                    tags[i]=NbtIo.read(in);
                }
                if (!new Chunk().pack(tags[i]).equals(b)) throw new IOException("encoding mismatch "+i);
            }
        }
    }

    static final class Writer implements Callable<Void> {
        final Input input;
        final FileChannel file;
        final int arm;
        final ByteBuffer header=ByteBuffer.allocateDirect(8192);
        final long[] releases=new long[N],start=new long[N],packed=new long[N],payload=new long[N],end=new long[N];
        final long[] cpuNs=new long[TICKS],allocated=new long[TICKS],waitNs=new long[TICKS],waitCpu=new long[TICKS];
        final long[] levelWait=new long[TICKS],levelCpu=new long[TICKS];
        final CountDownLatch ready=new CountDownLatch(1),go=new CountDownLatch(1);
        long anchor;

        Writer(Input input,FileChannel file,int arm) throws IOException {
            this.input=input;
            this.file=file;
            this.arm=arm;
            if (file.read(header,0)!=8192) throw new IOException("header");
            header.flip();
            for (var e:input.entries) e.payload().rewind();
        }

        public Void call() throws Exception {
            ready.countDown();
            go.await();
            for (int t=0;t<TICKS;t++) {
                long a=alloc(),c=cpu();
                for (int i=t*BATCH;i<(t+1)*BATCH;i++) {
                    var e=input.entries[i];
                    long due=anchor+t*PERIOD+input.requests[(arm&2)==0?t*BATCH:i];
                    releases[i]=due;
                    long before=now();
                    if (before<due) {
                        long token=cpu();
                        await(due);
                        waitCpu[t]+=cpu()-token;
                        waitNs[t]+=now()-before;
                    }
                    start[i]=now();
                    var bytes=(arm&4)==0?e.payload():new Chunk().pack(input.tags[i]);
                    packed[i]=now();
                    Duet33.put(file,bytes,e.at());
                    payload[i]=now();
                    header.putInt(e.slot(),e.offset());
                    header.putInt(e.slot()+4096,e.stamp());
                    Duet33.put(file,header.rewind(),0);
                    end[i]=now();
                }
                cpuNs[t]=cpu()-c;
                allocated[t]=alloc()-a;
            }
            return null;
        }

        void append(int w) {
            for (int i=0;i<N;i++) {
                region.append(w).append(',').append(i).append(',').append(releases[i]).append(',').append(start[i])
                      .append(',').append(packed[i]).append(',').append(payload[i]).append(',').append(end[i]).append('\n');
            }
            for (int t=0;t<TICKS;t++)
                batches.append(w).append(',').append(t).append(',').append(cpuNs[t]).append(',').append(allocated[t])
                       .append(',').append(waitNs[t]).append(',').append(waitCpu[t]).append(',')
                       .append(levelWait[t]).append(',').append(levelCpu[t]).append('\n');
        }
    }

    static void window(int fork,int w,int arm,Path root,Path fixture,Sync32.Input input,
                       Input plan,ExecutorService service) throws Exception {
        Path before=fixture.resolve("before"),expected=fixture.resolve("after");
        long setup=now();
        Path path=Files.copy(before,root.resolve("r.6.6.mca"));
        var samples=new Sync32.Sample[TICKS];
        for (int t=0;t<TICKS;t++) {
            var s=new Sync32.Sample();
            s.fork=fork; s.phase=w; s.cadence=1; s.index=t; s.mode=2+arm%2; s.warmup=w<0?1:0;
            samples[t]=s;
        }
        var gc=new Sync32.Sample();
        long ready,joined,padded,forced,used;
        int padding;
        Writer writer;
        try (var file=FileChannel.open(path,CREATE,READ,WRITE,DSYNC)) {
            file.force(true);
            writer=new Writer(plan,file,arm);
            Future<Void> task=service.submit(writer);
            writer.ready.await();
            Sync32.counters(gc,-1);
            ready=now();
            writer.anchor=ready+25_000_000L;
            writer.go.countDown();
            for (var s:samples) {
                s.due=writer.anchor+s.index*PERIOD+plan.level[s.index];
                long c=cpu(), waitStart=now();
                await(s.due);
                writer.levelWait[s.index]=now()-waitStart;
                writer.levelCpu[s.index]=cpu()-c;
                Sync32.trial(root,input,s);
            }
            task.get();
            joined=now();
            used=Duet33.heap();
            Sync32.counters(gc,1);
            long n=file.size();
            if (n!=Files.size(expected)) throw new IOException("region length");
            padding=(int)((4096-n%4096)%4096);
            if (padding>0) Duet33.put(file,ByteBuffer.allocate(1),n+padding-1);
            padded=now();
            file.force(true);
            forced=now();
        }
        long closed=now();
        long length=Files.size(expected);
        long mismatch=Files.mismatch(path,expected);
        if (mismatch!=(padding==0?-1:length) || Files.size(path)!=length+padding)
            throw new IOException("region readback at "+mismatch);
        try (var tail=new RandomAccessFile(path.toFile(),"r")) {
            tail.seek(length);
            for (int i=0;i<padding;i++) if (tail.read()!=0) throw new IOException("padding");
        }
        Files.delete(path);
        long verified=now();
        windows.append(w+","+arm+","+setup+","+ready+","+writer.anchor+","+joined+","+padded+","+forced+","+
            closed+","+verified+","+padding+","+used+","+gc.gcCount+","+gc.gcMs+"\n");
        for (var s:samples) files.append(arm).append(',').append(s.csv()).append('\n');
        writer.append(w);
    }

    public static void main(String[] args) throws Exception {
        Path root=Path.of(args[0]), fixture=Path.of(args[1]),out=Path.of(args[2]);
        int fork=Integer.parseInt(args[3]);
        String order=args[4];
        var input=Sync32.Input.load(args[5]);
        var plan=new Input(fixture);
        if (!Sync32.THREADS.isThreadCpuTimeEnabled() || !Sync32.THREADS.isThreadAllocatedMemoryEnabled())
            throw new AssertionError("thread counters");
        try (var executor=Executors.newSingleThreadExecutor()) {
            for (int i=0;i<order.length();i++)
                window(fork,i-8,order.charAt(i)-'0',root,fixture,input,plan,executor);
        }
        Files.writeString(out.resolve("files.csv"),files,CREATE_NEW);
        Files.writeString(out.resolve("region.csv"),region,CREATE_NEW);
        Files.writeString(out.resolve("windows.csv"),windows,CREATE_NEW);
        Files.writeString(out.resolve("batches.csv"),batches,CREATE_NEW);
        System.out.println("RELEASE_OK "+order.length()+" "+Files.getFileStore(root).type()+" "+Sync32.VM.maxMemory());
    }
}
