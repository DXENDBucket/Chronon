import java.io.*;
import java.lang.reflect.Field;
import java.nio.*;
import java.nio.channels.FileChannel;
import java.nio.file.*;
import java.util.concurrent.*;
import net.minecraft.Util;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.chunk.storage.RegionFile;
import net.minecraft.world.level.chunk.storage.RegionStorageInfo;

/** Compare preplanned, preplanned with external-file cleanup, and original RegionFile.write. */
public final class Region36 {
    static final int N=Release34.N, B=Release34.BATCH, T=Release34.TICKS;
    static final long PERIOD=Sync32.PERIOD;
    static final StringBuilder files=new StringBuilder("arm,"+Sync32.Sample.COLUMNS+"\n");
    static final StringBuilder region=new StringBuilder(
        "window,index,release,start,data_begin,data_end,head_begin,head_end,end,stamp\n");
    static final StringBuilder batches=new StringBuilder(
        "window,tick,cpu,alloc,wait_ns,wait_cpu,level_wait,level_wait_cpu\n");
    static final StringBuilder windows=new StringBuilder(
        "window,arm,setup,ready,anchor,joined,closed,verified,epoch0,epoch1,length,padding,calls,heap,gc_count,gc_ms\n");

    static long now() { return Sync32.now(); }
    static long cpu() { return Release34.cpu(); }
    static long alloc() { return Release34.alloc(); }
    static int stamp() { return (int)(Util.getEpochMillis()/1000L); }

    static final class Plan {
        final Release34.Input input;
        final ChunkPos[] positions=new ChunkPos[N];
        final Path before;
        final ByteBuffer expected;
        final int length,padding;
        Plan(Path fixture) throws IOException {
            input=new Release34.Input(fixture);
            before=fixture.resolve("before");
            byte[] raw=Files.readAllBytes(fixture.resolve("after"));
            length=raw.length;
            padding=(-length)&4095;
            expected=ByteBuffer.wrap(java.util.Arrays.copyOf(raw,length+padding));
            for (int i=0;i<N;i++) {
                var e=input.entries[i];
                int slot=e.slot()/4;
                positions[i]=new ChunkPos(192+slot%32,192+slot/32);
            }
        }

        // Only the 480 new epoch-second timestamps may differ from capture 33.
        int[] check(Path path,int lo,int hi) throws IOException {
            if (Files.size(path)!=length+padding || lo>hi) throw new IOException("size or clock");
            int[] times=new int[N];
            try (var file=FileChannel.open(path)) {
                var buf=ByteBuffer.allocate(8192);
                if (file.read(buf)!=8192) throw new IOException("short header");
                for (int i=0;i<N;i++) {
                    int p=input.entries[i].slot()+4096;
                    int t=buf.getInt(p);
                    if (t<lo || t>hi) throw new IOException("timestamp "+i);
                    times[i]=t;
                    buf.putInt(p,expected.getInt(p));
                }
                if (expected.slice(0,8192).mismatch(buf.flip())!=-1) throw new IOException("header");
                int offset=8192;
                while (offset<expected.limit()) {
                    int n=file.read(buf.clear());
                    if (n<=0 || expected.slice(offset,n).mismatch(buf.flip())!=-1)
                        throw new IOException("readback at "+offset);
                    offset+=n;
                }
            }
            return times;
        }
    }

    static final class Store extends RegionFile {
        final Path dir;
        final Plan plan;
        final FileChannel channel;
        final Channel36 trace;
        final ByteBuffer planned=ByteBuffer.allocateDirect(8192);
        final int mode;

        Store(Path path,Plan plan,int arm,Channel36.Fault fault) throws Exception {
            super(new RegionStorageInfo("chronon",null,"chunk"),path,path.getParent(),true);
            dir=path.getParent();
            this.plan=plan;
            mode=arm%3;
            Field f=RegionFile.class.getDeclaredField("file");
            f.setAccessible(true);
            var original=(FileChannel)f.get(this);
            if (original.read(planned,0)!=8192) throw new IOException("read header");
            planned.flip();
            for (var e:plan.input.entries) e.payload().rewind();
            if (arm>=3) {
                trace=new Channel36(original,fault);
                f.set(this,trace);
                channel=trace;
            } else {
                trace=null;
                channel=original;
            }
            flush();
        }

        void commit(int i) throws IOException {
            var e=plan.input.entries[i];
            var pos=plan.positions[i];
            if (mode==2) {
                super.write(pos,e.payload());
                return;
            }
            Duet33.put(channel,e.payload(),e.at());
            planned.putInt(e.slot(),e.offset());
            planned.putInt(e.slot()+4096,stamp());
            Duet33.put(channel,planned.rewind(),0);
            if (mode==1) Files.deleteIfExists(dir.resolve("c."+pos.x+"."+pos.z+".mcc"));
        }

        @Override public void close() throws IOException {
            if (trace!=null) trace.recording=false;
            super.close();
        }
    }

    static final class Writer implements Callable<Void> {
        final Store store;
        final long[] releases=new long[N],start=new long[N],end=new long[N];
        final long[] cpuNs=new long[T],allocated=new long[T],waitNs=new long[T],waitCpu=new long[T];
        final long[] levelWait=new long[T],levelCpu=new long[T];
        final CountDownLatch ready=new CountDownLatch(1),go=new CountDownLatch(1);
        long anchor;

        Writer(Store store) { this.store=store; }

        public Void call() throws Exception {
            ready.countDown();
            go.await();
            for (int t=0;t<T;t++) {
                long a=alloc(),c=cpu();
                for (int i=t*B;i<(t+1)*B;i++) {
                    long due=anchor+t*PERIOD+store.plan.input.requests[i];
                    releases[i]=due;
                    long before=now();
                    if (before<due) {
                        long token=cpu();
                        Release34.await(due);
                        waitCpu[t]+=cpu()-token;
                        waitNs[t]+=now()-before;
                    }
                    start[i]=now();
                    store.commit(i);
                    end[i]=now();
                }
                cpuNs[t]=cpu()-c;
                allocated[t]=alloc()-a;
            }
            return null;
        }

        void append(int w,int[] stamps) throws IOException {
            var s=store.trace;
            if (s!=null && s.calls!=2*N) throw new IOException("call count");
            for (int i=0;i<N;i++) {
                if (s!=null) s.check(i,store.plan.input.entries[i]);
                region.append(w).append(',').append(i).append(',').append(releases[i]).append(',').append(start[i]);
                for (int k=2*i;k<2*i+2;k++)
                    region.append(',').append(s==null?0:s.begin[k]).append(',').append(s==null?0:s.end[k]);
                region.append(',').append(end[i]).append(',').append(stamps[i]).append('\n');
            }
            for (int t=0;t<T;t++)
                batches.append(w+","+t+","+cpuNs[t]+","+allocated[t]+","+waitNs[t]+","+waitCpu[t]+","+
                        levelWait[t]+","+levelCpu[t]+"\n");
        }
    }

    static void window(int fork,int w,int arm,Path root,Sync32.Input input,
                       Plan plan,ExecutorService service) throws Exception {
        long setup=now();
        Path path=Files.copy(plan.before,root.resolve("r.6.6.mca"));
        var samples=new Sync32.Sample[T];
        for (int t=0;t<T;t++) {
            var s=new Sync32.Sample();
            s.fork=fork; s.phase=w; s.cadence=1; s.index=t; s.mode=2; s.warmup=w<0?1:0;
            samples[t]=s;
        }
        var gc=new Sync32.Sample();
        long ready,joined,used;
        int lo,hi;
        Writer writer;
        try (var store=new Store(path,plan,arm,Channel36.Fault.NONE)) {
            writer=new Writer(store);
            Future<Void> task=service.submit(writer);
            writer.ready.await();
            Sync32.counters(gc,-1);
            lo=stamp();
            ready=now();
            writer.anchor=ready+25_000_000L;
            writer.go.countDown();
            for (var s:samples) {
                s.due=writer.anchor+s.index*PERIOD+plan.input.level[s.index];
                long c=cpu(), waitStart=now();
                Release34.await(s.due);
                writer.levelWait[s.index]=now()-waitStart;
                writer.levelCpu[s.index]=cpu()-c;
                Sync32.trial(root,input,s);
            }
            task.get();
            joined=now();
            hi=stamp();
            used=Duet33.heap();
            Sync32.counters(gc,1);
            if (store.channel.size()!=plan.length) throw new IOException("region length");
        }
        long closed=now();
        int[] stamps=plan.check(path,lo,hi);
        Files.delete(path);
        long verified=now();
        var trace=writer.store.trace;
        windows.append(w+","+arm+","+setup+","+ready+","+writer.anchor+","+joined+","+closed+","+verified+","+
                lo+","+hi+","+plan.length+","+plan.padding+","+(trace==null?0:trace.calls)+","+
                used+","+gc.gcCount+","+gc.gcMs+"\n");
        for (var s:samples) files.append(arm).append(',').append(s.csv()).append('\n');
        writer.append(w,stamps);
    }

    public static void main(String[] args) throws Exception {
        Path root=Path.of(args[0]), fixture=Path.of(args[1]),out=Path.of(args[2]);
        int fork=Integer.parseInt(args[3]);
        String order=args[4];
        var input=Sync32.Input.load(args[5]);
        var plan=new Plan(fixture);
        if (!Sync32.THREADS.isThreadCpuTimeEnabled() || !Sync32.THREADS.isThreadAllocatedMemoryEnabled())
            throw new AssertionError("thread counters");
        for (ChunkPos p:plan.positions) if (Files.exists(root.resolve("c."+p.x+"."+p.z+".mcc")))
            throw new IOException("expected empty temporary folder");
        try (var executor=Executors.newSingleThreadExecutor()) {
            for (int i=0;i<order.length();i++)
                window(fork,i-6,order.charAt(i)-'0',root,input,plan,executor);
        }
        Files.writeString(out.resolve("files.csv"),files,StandardOpenOption.CREATE_NEW);
        Files.writeString(out.resolve("region.csv"),region,StandardOpenOption.CREATE_NEW);
        Files.writeString(out.resolve("windows.csv"),windows,StandardOpenOption.CREATE_NEW);
        Files.writeString(out.resolve("batches.csv"),batches,StandardOpenOption.CREATE_NEW);
        System.out.println("REGION_OK "+order.length()+" "+Files.getFileStore(root).type()+" "+Sync32.VM.maxMemory());
    }
}
