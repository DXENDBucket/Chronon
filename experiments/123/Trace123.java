package research.line;

import com.sun.management.ThreadMXBean;
import java.io.*;
import java.lang.management.ManagementFactory;
import java.nio.file.*;
import java.security.*;
import java.util.HexFormat;
import net.minecraft.nbt.*;
import net.minecraft.server.level.ServerLevel;

/** One serial main-thread measurement at actual ChunkMap.save. No second provider call. */
public final class Trace123 {
    static final ThreadMXBean cpu=(ThreadMXBean) ManagementFactory.getThreadMXBean();
    static final StringBuilder cuts=new StringBuilder(
        "step,x,z,ns,cpu_ns,alloc_B,blocks,block_ns,items,item_ns,copy_ns,check_ns,extra_B,sha256\n");
    static final StringBuilder ticks=new StringBuilder(
        "step,tick_ns,flush_ns,cpu_ns,alloc_B,heap_B\n");
    public static int blocks,items;
    public static long blockNs,itemNs;
    static long a,b,c,start,base,mem;
    static Thread owner,serial;
    static boolean detail;
    static ByteArrayOutputStream data=new ByteArrayOutputStream();
    static DataOutputStream stream=new DataOutputStream(data);

    public static boolean target(ServerLevel w,int x,int z) {
        return Thread.currentThread()==owner && w==Bench49.world && x>=0 && x<4 && z>=0 && z<4;
    }

    public static boolean inside() { return Thread.currentThread()==serial; }

    public static void start() {
        blocks=items=0;
        blockNs=itemNs=0;
        serial=owner;
        c=cpu.getCurrentThreadAllocatedBytes();
        b=cpu.getCurrentThreadCpuTime();
        a=System.nanoTime();
    }

    static String digest(CompoundTag value) {
        try {
            data.reset();
            NbtIo.write(value,stream);
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(data.toByteArray()));
        } catch (Exception e) { throw new AssertionError(e); }
    }

    public static void end(int x,int z,CompoundTag value) {
        long cost=System.nanoTime()-a;
        long thread=cpu.getCurrentThreadCpuTime()-b;
        long used=cpu.getCurrentThreadAllocatedBytes()-c;
        serial=null;
        long copy=0,verify=0,extra=0;
        String signature="-";
        if (detail) {
            long alloc=cpu.getCurrentThreadAllocatedBytes();
            long t=System.nanoTime();
            var frozen=value.copy();
            long u=System.nanoTime();
            Bench49.check(frozen.equals(value));
            long v=System.nanoTime();
            extra=cpu.getCurrentThreadAllocatedBytes()-alloc;
            copy=u-t;
            verify=v-u;
            // Hash the original: a deep copy need not preserve compound insertion order.
            if (z==0 && (x==0 || x==2)) signature=digest(value);
        }
        cuts.append(Bench49.step);
        for (long n:new long[]{x,z,cost,thread,used,blocks,blockNs,items,itemNs,copy,verify,extra})
            cuts.append(',').append(n);
        cuts.append(',').append(signature).append('\n');
    }

    static void head() {
        mem=cpu.getCurrentThreadAllocatedBytes();
        base=cpu.getCurrentThreadCpuTime();
        start=System.nanoTime();
    }

    static void save(net.minecraft.server.MinecraftServer s) throws IOException {
        owner=Thread.currentThread();
        long t=System.nanoTime();
        try { Bench49.check(s.saveEverything(true,true,true)); }
        finally { owner=null; }
        long u=System.nanoTime();
        long thread=cpu.getCurrentThreadCpuTime()-base;
        long alloc=cpu.getCurrentThreadAllocatedBytes()-mem;
        var rt=Runtime.getRuntime();
        ticks.append(Bench49.step).append(',').append(u-start).append(',').append(u-t)
            .append(',').append(thread).append(',').append(alloc).append(',')
            .append(rt.totalMemory()-rt.freeMemory()).append('\n');
        // After flush, retain two compressed, pre-shutdown Anvil records per cut.
        try (var f=new RandomAccessFile("world/region/r.0.0.mca","r")) {
            for (int x:new int[]{0,2}) {
                f.seek(4L*x);
                int loc=f.readInt();
                Bench49.check((loc>>>8)>=2);
                f.seek(4096L*(loc>>>8));
                int n=f.readInt();
                Bench49.check(n>0 && n+4<=(loc&255)*4096);
                var bytes=new byte[n];
                f.readFully(bytes);
                Files.write(Path.of("sample-"+Bench49.step+"-"+x+".bin"),bytes);
            }
        }
    }

    static void finish() throws IOException {
        Files.writeString(Path.of("cuts.csv"),cuts);
        Files.writeString(Path.of("time.csv"),ticks);
    }
}
