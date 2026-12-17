package research.line;

import java.io.IOException;
import java.lang.management.ManagementFactory;
import java.nio.file.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.chunk.ChunkAccess;

public final class Writes107 {
    static int issued;
    static final AtomicInteger done=new AtomicInteger(),failed=new AtomicInteger();
    static ServerLevel world;
    static long ns;
    static int encoded;
    static final StringBuilder clock=new StringBuilder("lo_ns,up_ms,hi_ns\n");
    static final StringBuilder log=new StringBuilder("step,inside,x,z,begin_ns,end_ns\n");
    private static final java.lang.management.RuntimeMXBean rt=ManagementFactory.getRuntimeMXBean();

    static void anchor() {
        long a=System.nanoTime(),ms=rt.getUptime(),b=System.nanoTime();
        clock.append(a-Bench49.epoch).append(',').append(ms).append(',').append(b-Bench49.epoch).append('\n');
    }
    static void start(ServerLevel w) {
        world=w;
        anchor();
    }
    static void finish() throws IOException {
        anchor();
        Files.writeString(Path.of("clock.csv"),clock);
        Files.writeString(Path.of("encode.csv"),log);
        world=null;
    }
    public static void encoded(ServerLevel w,ChunkAccess chunk,long a,long b) {
        if (w!=world) return;
        var p=chunk.getPos();
        if ((p.x|p.z)<0 || (p.x|p.z)>3) return;
        if (Bench49.active) { ns+=b-a; encoded++; }
        log.append(Bench49.step).append(',').append(Bench49.active?1:0).append(',')
           .append(p.x).append(',').append(p.z).append(',').append(a-Bench49.epoch).append(',')
           .append(b-Bench49.epoch).append('\n');
    }
    public static void observe(CompletableFuture<Void> f) {
        if (world==null) return;
        issued++;
        f.whenComplete((v,t)->{
            if (t!=null) failed.incrementAndGet();
            done.incrementAndGet();
        });
    }
}
