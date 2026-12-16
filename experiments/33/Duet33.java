import java.io.*;
import java.nio.*;
import java.nio.channels.FileChannel;
import java.nio.file.*;
import java.util.concurrent.*;
import java.util.concurrent.locks.LockSupport;
import static java.nio.file.StandardOpenOption.*;

/** Fixed release times, a single ordered region writer and the unchanged experiment 32 foreground. */
public final class Duet33 {
    static final int BATCH=40, TICKS=12, N=BATCH*TICKS;
    static final long PERIOD=Sync32.PERIOD;
    static final StringBuilder files=new StringBuilder("arm,"+Sync32.Sample.COLUMNS+"\n");
    static final StringBuilder region=new StringBuilder("window,index,slot,at,bytes,begin,data,end\n");
    static final StringBuilder windows=new StringBuilder(
        "window,arm,setup,ready,anchor,joined,padded,forced,closed,verified,padding,heap,gc_count,gc_ms\n");
    static final StringBuilder batches=new StringBuilder("window,tick,cpu,alloc\n");

    record Entry(int slot,int at,ByteBuffer payload,int offset,int stamp) {}

    static Entry[] load(Path fixture) throws IOException {
        Entry[] entries=new Entry[N];
        try (var in=new DataInputStream(new BufferedInputStream(Files.newInputStream(fixture.resolve("plan"))));
             var after=Files.newInputStream(fixture.resolve("after"))) {
            var finalHeader=ByteBuffer.wrap(after.readNBytes(8192));
            for (int i=0;i<N;i++) {
                int slot=in.readInt(), at=in.readInt(), length=in.readInt();
                var data=in.readNBytes(length);
                if (data.length!=length || (finalHeader.getInt(slot)>>>8)*4096!=at)
                    throw new IOException("invalid plan");
                entries[i]=new Entry(slot,at,ByteBuffer.wrap(data),finalHeader.getInt(slot),finalHeader.getInt(slot+4096));
            }
            if (in.read()!=-1) throw new IOException("plan length");
        }
        return entries;
    }

    static long now() { return Sync32.now(); }
    static long cpu() { return Sync32.THREADS.getCurrentThreadCpuTime(); }
    static long alloc() { return Sync32.THREADS.getCurrentThreadAllocatedBytes(); }
    static long heap() { return Sync32.VM.totalMemory()-Sync32.VM.freeMemory(); }

    static void put(FileChannel file,ByteBuffer b,long at) throws IOException {
        int n=b.remaining();
        if (file.write(b,at)!=n) throw new IOException("short positional write");
    }

    static final class Writer implements Callable<Void> {
        final FileChannel file;
        final Entry[] plan;
        final ByteBuffer header;
        final long[] start=new long[N],payload=new long[N],end=new long[N];
        final long[] cpuNs=new long[TICKS],allocated=new long[TICKS];
        final CountDownLatch ready=new CountDownLatch(1),go=new CountDownLatch(1);
        long anchor;

        Writer(FileChannel file,Entry[] plan) throws IOException {
            this.file=file;
            this.plan=plan;
            header=ByteBuffer.allocateDirect(8192);
            if (file.read(header,0)!=8192) throw new IOException("header");
            header.flip();
            for (Entry e:plan) e.payload.rewind();
        }

        public Void call() throws Exception {
            ready.countDown();
            go.await();
            for (int t=0;t<TICKS;t++) {
                long delay;
                while ((delay=anchor+t*PERIOD-now())>0) LockSupport.parkNanos(delay);
                long a=alloc(),c=cpu();
                for (int i=t*BATCH;i<(t+1)*BATCH;i++) {
                    Entry e=plan[i];
                    start[i]=now();
                    put(file,e.payload,e.at);
                    payload[i]=now();
                    header.putInt(e.slot,e.offset);
                    header.putInt(e.slot+4096,e.stamp);
                    put(file,header.rewind(),0);
                    end[i]=now();
                }
                cpuNs[t]=cpu()-c;
                allocated[t]=alloc()-a;
            }
            return null;
        }

        void append(int w) {
            for (int i=0;i<N;i++) {
                Entry e=plan[i];
                region.append(w).append(',').append(i).append(',').append(e.slot).append(',').append(e.at)
                      .append(',').append(e.payload.limit()).append(',').append(start[i]).append(',')
                      .append(payload[i]).append(',').append(end[i]).append('\n');
            }
            for (int t=0;t<TICKS;t++)
                batches.append(w).append(',').append(t).append(',').append(cpuNs[t]).append(',').append(allocated[t]).append('\n');
        }
    }

    static void window(int fork,int w,int arm,Path root,Path fixture,Sync32.Input input,
                       Entry[] plan,ExecutorService service) throws Exception {
        boolean busy=arm>=2;
        Path before=fixture.resolve("before"),expected=busy?fixture.resolve("after"):before;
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
            writer=new Writer(file,plan);
            Future<Void> task=busy?service.submit(writer):null;
            if (busy) writer.ready.await();
            Sync32.counters(gc,-1);
            ready=now();
            writer.anchor=ready+25_000_000L;
            writer.go.countDown();
            for (var s:samples) {
                s.due=writer.anchor+s.index*PERIOD;
                Sync32.trial(root,input,s);
            }
            if (busy) task.get();
            joined=now();
            used=heap();
            Sync32.counters(gc,1);
            long n=file.size();
            if (n!=Files.size(expected)) throw new IOException("region length");
            padding=(int)((4096-n%4096)%4096);
            if (padding>0) put(file,ByteBuffer.allocate(1),n+padding-1);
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
        if (busy) writer.append(w);
    }

    public static void main(String[] args) throws Exception {
        Path root=Path.of(args[0]), fixture=Path.of(args[1]),out=Path.of(args[2]);
        int fork=Integer.parseInt(args[3]);
        String order=args[4];
        var input=Sync32.Input.load(args[5]);
        var plan=load(fixture);
        if (!Sync32.THREADS.isThreadCpuTimeEnabled() || !Sync32.THREADS.isThreadAllocatedMemoryEnabled())
            throw new AssertionError("thread counters");
        try (var executor=Executors.newSingleThreadExecutor()) {
            for (int i=0;i<order.length();i++)
                window(fork,i-4,order.charAt(i)-'0',root,fixture,input,plan,executor);
        }
        Files.writeString(out.resolve("files.csv"),files,CREATE_NEW);
        Files.writeString(out.resolve("region.csv"),region,CREATE_NEW);
        Files.writeString(out.resolve("windows.csv"),windows,CREATE_NEW);
        Files.writeString(out.resolve("batches.csv"),batches,CREATE_NEW);
        System.out.println("DUET_OK "+order.length()+" "+Files.getFileStore(root).type()+" "+Sync32.VM.maxMemory());
    }
}
