import java.io.*;
import java.nio.*;
import java.nio.channels.FileChannel;
import java.nio.file.*;
import java.util.HexFormat;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.chunk.storage.RegionFile;
import net.minecraft.world.level.chunk.storage.RegionStorageInfo;
import static java.nio.file.StandardOpenOption.*;

/** Fixed 40-chunk arrivals. Only the benchmark input and the final oracle see the capture. */
final class Replay37 {
    static final int T=12, B=40;
    static final StringBuilder batches=new StringBuilder(
        "window,arm,tick,due,start,encoded,written,ack,cpu,alloc,wait_cpu,bytes\n");
    static final StringBuilder windows=new StringBuilder(
        "window,arm,setup,ready,done,closed,decoded,exported,verified,preload,setup_cpu,setup_alloc,"+
        "post_cpu,post_alloc,heap,gc_count,gc_ms,log_bytes,sha256\n");

    static long now() { return Sync32.now(); }
    static long cpu() { return Release34.cpu(); }
    static long alloc() { return Release34.alloc(); }

    static final class Anvil extends RegionFile {
        Anvil(Path path) throws IOException {
            super(new RegionStorageInfo("chronon",null,"chunk"),path,path.getParent(),true);
            flush();
        }

        static ByteBuffer pack(byte[] raw) throws IOException {
            byte[] z=Wal37.compress(raw);
            return ByteBuffer.allocate(5+z.length).putInt(z.length+1).put((byte)2).put(z).flip();
        }

        void put(int slot,ByteBuffer b) throws IOException {
            super.write(new ChunkPos(192+slot%32,192+slot/32),b);
        }
    }

    static long checkpoint(Path path,Wal37.Recovery recovery) throws IOException {
        try (var store=new Anvil(path)) {
            for (var frame:recovery.groups())
                for (var e:frame) store.put(e.slot(),Anvil.pack(e.raw()));
        }
        return now();
    }

    static void window(Path root,Path out,Region36.Plan plan,Wal37.Edit[][] input,int w,int arm) throws Exception {
        Path dir=Files.createTempDirectory(root,"region");
        Path path=Files.copy(plan.before,dir.resolve("r.6.6.mca"));
        Path wal=dir.resolve("log");
        long[][] metrics=new long[T][9];
        var gc=new Sync32.Sample();
        Sync32.counters(gc,-1);
        int lo=Region36.stamp();
        long ready,done,setupCpu=cpu(),setupAlloc=alloc(),preload=0,setup=now();
        boolean direct=arm==0;
        try (var store=direct?new Anvil(path):null;
             var file=direct?null:FileChannel.open(wal,CREATE_NEW,WRITE)) {
            var state=direct?null:new Wal37.State(Files.readAllBytes(plan.before));
            if (arm==2)
                for (var group:input) for (var e:group) preload+=state.get(e.slot()).length;
            setupAlloc=alloc()-setupAlloc;
            setupCpu=cpu()-setupCpu;
            ready=now();
            for (int t=0;t<T;t++) {
                var group=input[t];
                long due=ready+t*Sync32.PERIOD;
                long wait=cpu();
                Release34.await(due);
                long c=cpu(),a=alloc(),start=now(),encoded,written,bytes=0;
                if (direct) {
                    var packed=new ByteBuffer[B];
                    for (int i=0;i<B;i++) {
                        packed[i]=Anvil.pack(group[i].raw());
                        bytes+=packed[i].remaining()+8192;
                    }
                    encoded=now();
                    for (int i=0;i<B;i++) store.put(group[i].slot(),packed[i]);
                    written=now();
                } else {
                    var frame=Wal37.encode(state,group,arm>=2);
                    encoded=now();
                    var data=ByteBuffer.wrap(frame.bytes());
                    bytes=data.remaining();
                    while (data.hasRemaining()) Wal37.require(file.write(data)>0,"no write progress");
                    written=now();
                    file.force(true);
                    state.apply(group,frame.digest());
                }
                long ack=now();
                var m=metrics[t];
                m[0]=due; m[1]=start; m[2]=encoded; m[3]=written; m[4]=ack;
                m[5]=cpu()-c; m[6]=alloc()-a; m[7]=c-wait; m[8]=bytes;
            }
            done=now();
        }
        long closed=now(),decoded=closed,exported=closed,postCpu=cpu(),postAlloc=alloc();
        byte[] log=null;
        if (!direct) {
            log=Files.readAllBytes(wal);
            var r=Wal37.recover(Files.readAllBytes(plan.before),log,T);
            Wal37.require(r.consumed()==log.length && r.groups().size()==T,"incomplete replay");
            decoded=now();
            exported=checkpoint(path,r);
        }
        postCpu=cpu()-postCpu;
        postAlloc=alloc()-postAlloc;
        long heap=Duet33.heap();
        Sync32.counters(gc,1);
        plan.check(path,lo,Region36.stamp());
        long verified=now();
        String sha=direct?"-":HexFormat.of().formatHex(Wal37.hash(log,0,log.length));
        if (arm==2 && w>=0 && w<4) Files.write(out.resolve("delta.wal"),log,CREATE_NEW);
        windows.append(w+","+arm+","+setup+","+ready+","+done+","+closed+","+decoded+","+exported+","+
                verified+","+preload+","+setupCpu+","+setupAlloc+","+postCpu+","+postAlloc+","+heap+","+
                gc.gcCount+","+gc.gcMs+","+(direct?0:log.length)+","+sha+"\n");
        for (int t=0;t<T;t++) {
            batches.append(w+","+arm+","+t);
            for (long value:metrics[t]) batches.append(',').append(value);
            batches.append('\n');
        }
        Files.delete(path);
        if (!direct) Files.delete(wal);
        Files.delete(dir);
    }

    public static void main(String[] args) throws Exception {
        Path root=Path.of(args[0]), fixture=Path.of(args[1]), out=Path.of(args[2]);
        String order=args[3];
        if (!Sync32.THREADS.isThreadCpuTimeEnabled() || !Sync32.THREADS.isThreadAllocatedMemoryEnabled())
            throw new AssertionError("thread counters");
        var plan=new Region36.Plan(fixture);
        Wal37.Edit[][] input=new Wal37.Edit[T][B];
        for (int i=0;i<T*B;i++) {
            var e=plan.input.entries[i];
            var b=e.payload();
            input[i/B][i%B]=new Wal37.Edit(e.slot()/4,Wal37.inflate(b.array(),5,b.limit()-5));
        }
        for (int i=0;i<order.length();i++)
            window(root,out,plan,input,i-4,order.charAt(i)-'0');
        Files.writeString(out.resolve("batches.csv"),batches,CREATE_NEW);
        Files.writeString(out.resolve("windows.csv"),windows,CREATE_NEW);
        System.out.println("WAL_OK "+order.length()+" "+Files.getFileStore(root).type()+" "+Sync32.VM.maxMemory());
    }
}
