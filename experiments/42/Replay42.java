import com.sun.management.ThreadMXBean;
import java.io.*;
import java.lang.management.ManagementFactory;
import java.nio.*;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.locks.LockSupport;
import net.minecraft.nbt.*;
import net.minecraft.world.level.ChunkPos;

public final class Replay42 {
    static final int ROWS=13,N=20;
    static final long PERIOD=50_000_000L;
    static final ThreadMXBean bean=(ThreadMXBean)ManagementFactory.getThreadMXBean();
    record Item(ChunkPos pos,CompoundTag tag,byte[] raw,byte[] frame) {}
    final Item[][][] input=new Item[6][ROWS][N];
    final Path before;
    final StringBuilder batches=new StringBuilder(
        "window,mode,arm,row,late,work,cpu,alloc,hits,skip,data,heads,bytes,forces,data_ns,head_ns,force_ns,retained,peak,heap,lo,hi\n");
    final StringBuilder windows=new StringBuilder(
        "window,mode,arm,open_ns,tail_ns,close_ns,verify_ns,length,final_force_ns,gc_count,gc_ms\n");

    static void check(boolean ok,String msg) {
        if (!ok) throw new AssertionError(msg);
    }

    Replay42(Path folder,int trace) throws Exception {
        before=folder.resolve("before");
        try (var in=new DataInputStream(new BufferedInputStream(Files.newInputStream(folder.resolve("input"+trace))))) {
            for (var mode:input) for (var group:mode) for (int n=0;n<N;n++) {
                int k=in.readInt();
                var pos=new ChunkPos(192+k%32,192+k/32);
                var raw=in.readNBytes(in.readInt());
                var frame=in.readNBytes(in.readInt());
                var tag=NbtIo.read(new DataInputStream(new ByteArrayInputStream(raw)));
                var buf=new ByteArrayOutputStream();
                NbtIo.write(tag,new DataOutputStream(buf));
                check(Arrays.equals(raw,buf.toByteArray()),"NBT order");
                group[n]=new Item(pos,tag,raw,frame);
            }
            check(in.read()==-1,"input tail");
        }
    }

    static void readback(ByteBuffer data,Item item,int lo,int hi) {
        int k=Store42.slot(item.pos);
        int ts=data.getInt(4096+k*4);
        check(lo<=ts && ts<=hi,"timestamp");
        int packed=data.getInt(k*4);
        int p=(packed>>>8)*4096;
        check(p>=8192 && (packed&255)==1 && data.slice(p,item.frame.length).equals(ByteBuffer.wrap(item.frame)),
              "payload "+k);
    }

    static long[] gc() {
        long n=0,ms=0;
        for (var b:ManagementFactory.getGarbageCollectorMXBeans()) {
            n+=b.getCollectionCount();
            ms+=b.getCollectionTime();
        }
        return new long[]{n,ms};
    }
    static long now() { return System.nanoTime(); }
    static long cpu() { return bean.getCurrentThreadCpuTime(); }
    static long alloc() { return bean.getCurrentThreadAllocatedBytes(); }

    void window(Path dir,int window,int mode,int arm,boolean paced) throws Exception {
        var file=Files.copy(before,dir.resolve("r.6.6.mca"));
        var gc0=gc();
        long a=now(),open,tail,close,finalForce;
        int lo=0,hi=0;
        try (var store=new Store42(file,arm)) {
            open=now()-a;
            var io=store.io;
            long anchor=now();
            for (int r=0;r<ROWS;r++) {
                long due=anchor+PERIOD*r;
                if (paced) {
                    long ns;
                    while ((ns=due-now())>0) LockSupport.parkNanos(ns);
                }
                io.reset();
                store.hits=store.skipped=0;
                lo=Store42.nowSeconds();
                long c=cpu(),b=alloc(),t=now();
                for (var item:input[mode][r]) store.save(item.pos,item.tag);
                if (r==0 || mode>=3) store.flush();
                long work=now()-t,allocated=alloc()-b,used=cpu()-c;
                hi=Store42.nowSeconds();
                var rt=Runtime.getRuntime();
                row(batches,window,mode,arm,r,paced?Math.max(0,t-due):0,work,used,allocated,store.hits,store.skipped,
                    io.data,io.heads,io.bytes,io.forces,io.dataTime,io.headTime,io.forceTime,store.retained,
                    store.peak,rt.totalMemory()-rt.freeMemory(),lo,hi);
            }
            io.reset();
            long t=now();
            if (mode<3) store.flush();
            tail=now()-t;
            finalForce=io.forceTime;
            a=now();
        }
        close=now()-a;
        a=now();
        var data=ByteBuffer.wrap(Files.readAllBytes(file));
        for (var item:input[mode][ROWS-1]) readback(data,item,lo,hi);
        long verified=now()-a;
        var gc1=gc();
        row(windows,window,mode,arm,open,tail,close,verified,data.limit(),finalForce,gc1[0]-gc0[0],gc1[1]-gc0[1]);
        Files.delete(file);
    }
    static void row(StringBuilder out,long... values) {
        for (long v:values) out.append(v).append(',');
        out.setCharAt(out.length()-1,'\n');
    }
    public static void main(String[] args) throws Exception {
        Path root=Path.of(args[0]),dir=Path.of(args[1]),dest=Path.of(args[2]);
        var replay=new Replay42(root,Integer.parseInt(args[3]));
        var plan=args[4].split(",");
        check(plan.length==28,"plan");
        for (int i=0;i<plan.length;i++) {
            int code=Integer.parseInt(plan[i]);
            replay.window(dir,i-4,code/4,code%4,i>=4);
        }
        Files.writeString(dest.resolve("batches.csv"),replay.batches);
        Files.writeString(dest.resolve("windows.csv"),replay.windows);
        System.out.println("REPLAY_OK 28 7280");
    }
}
