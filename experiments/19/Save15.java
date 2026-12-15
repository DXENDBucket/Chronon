package research.deadlines;

import com.sun.management.ThreadMXBean;
import it.unimi.dsi.fastutil.longs.Long2LongMap;
import net.minecraft.nbt.*;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.*;
import net.minecraft.world.level.ChunkPos;
import java.io.*;
import java.nio.file.*;
import java.security.*;
import java.util.*;
import java.util.concurrent.CompletableFuture;
import java.util.zip.InflaterInputStream;
import static research.deadlines.Barrels.*;

/** Experiment 15 clock callbacks and experiment 18 tick callbacks for this private probe. */
public final class Save15 {
    static final int FORK=Integer.getInteger("chronon.fork");
    static final int[] RATES={10,20,40,0};
    static final int FIRST=300, PERIOD=260, LENGTH=96;
    static final ThreadMXBean bean=(ThreadMXBean)java.lang.management.ManagementFactory.getThreadMXBean();
    static final Map<CompoundTag,Write> byTag=Collections.synchronizedMap(new IdentityHashMap<>());
    static final List<Write> writes=new ArrayList<>();
    static final List<Write> other=new ArrayList<>();
    static final List<Sample> ticks=new ArrayList<>();
    static final StringBuilder io=new StringBuilder("phase,rate,row,x,z,request,submit,enter,leave,done,full,palettes\n");
    static ChunkMap map;
    static Sample current;
    static int phase, rate, step;
    static long origin, bytes, cpu, lastGame;
    static boolean active;

    static class Sample {
        int tick, offset, row=-1, qin, qout, observed, dirty, blocked, left, submitted, serialized;
        long begin, finish, saveStart, saveEnd, change, cpu, alloc, heap;
        final long[] starts=new long[8], costs=new long[8];
    }

    static class Write {
        CompoundTag tag;
        ChunkPos pos;
        int row, tick, triggered;
        long request,submit;
        volatile long enter,leave,done;
        volatile boolean failed;
    }

    public static void begin(MinecraftServer server,boolean quiet,boolean flush,boolean force) {
        if (current==null) return;
        if (active || !quiet || flush || force || current.row<0 || current.saveStart!=0)
            throw new AssertionError("unexpected save");
        active=true;
        current.saveStart=System.nanoTime()-origin;
    }

    public static void end(boolean ok) {
        if (!active) return;
        current.saveEnd=System.nanoTime()-origin;
        active=false;
        if (!ok) throw new AssertionError("save failed");
    }

    static int dirty(ServerLevel level,int row) {
        int n=0;
        for (int i=row*BATCH;i<(row+1)*BATCH;i++) {
            var p=position(i);
            if (level.getChunkSource().getChunkNow(p.x,p.z).isUnsaved()) n++;
        }
        return n;
    }

    public static void observe(ChunkMap m,Long2LongMap times) {
        if (!active || map!=m) return;
        current.observed++;
        long now=System.currentTimeMillis();
        for (int i=current.row*BATCH;i<(current.row+1)*BATCH;i++)
            if (times.getOrDefault(position(i).toLong(),-1L)>now) current.blocked++;
    }

    public static void enter(int id) {
        if (active) current.starts[id]=System.nanoTime();
    }

    public static void leave(int id) {
        if (!active) return;
        current.costs[id]+=System.nanoTime()-current.starts[id];
        if (id==2) current.serialized++;
    }

    public static void schedule(ChunkPos pos,CompoundTag tag) {
        if (current==null) return;
        Write w=new Write();
        w.tag=tag;
        w.pos=pos;
        w.row=current.row;
        w.tick=current.tick;
        w.triggered=active?1:0;
        if (pos.x>=192 && pos.x<224 && pos.z>=200 && pos.z<216) {
            if (!active) throw new AssertionError("unscheduled barrel write "+pos);
            current.submitted++;
            writes.add(w);
        } else {
            other.add(w);
        }
        byTag.put(tag,w);
        w.request=System.nanoTime()-origin;
    }

    public static void submitted(CompoundTag tag,CompletableFuture<Void> future) {
        if (current==null) return;
        Write w=byTag.get(tag);
        w.submit=System.nanoTime()-origin;
        future.whenComplete((ignored,err)->{
            w.failed=err!=null;
            w.done=System.nanoTime()-origin;
        });
    }

    public static void storage(CompoundTag tag,boolean entering) {
        Write w=byTag.get(tag);
        if (w==null) return;
        if (entering) w.enter=System.nanoTime()-origin;
        else w.leave=System.nanoTime()-origin;
    }

    public static void head(MinecraftServer server) throws IOException {
        int tick=server.getTickCount()+1;
        var level=server.overworld();
        if (FORK<0) {
            if (tick==1) {
                var expected=Files.readString(Path.of("verify.txt")).split(",");
                if (level.getGameTime()!=Long.parseLong(expected[0])) throw new AssertionError("game time");
                load(level,false);
                verify(level,Integer.parseInt(expected[1]));
                System.out.println("CHECKED_19");
                server.halt(false);
            }
            return;
        }
        if (tick==1) {
            map=level.getChunkSource().chunkMap;
            load(level,false);
            verify(level,0);
            origin=System.nanoTime();
        }
        if (tick==60) {
            if (!server.saveEverything(true,false,false)) throw new AssertionError("prime");
        }
        if (tick<FIRST) return;
        int offset=(tick-FIRST)%PERIOD;
        if (offset>=LENGTH) return;
        var s=new Sample();
        s.tick=tick;
        s.offset=offset;
        int gap=rate==10 ? 2 : 1;
        if (offset%gap==0 && offset/gap<ROWS) s.row=offset/gap;
        current=s;
        ticks.add(s);
        s.qin=server.getPendingTasksCount();
        bytes=bean.getCurrentThreadAllocatedBytes();
        cpu=bean.getCurrentThreadCpuTime();
        s.begin=System.nanoTime()-origin;
        if (s.row<0) return;
        for (int i=BATCH*s.row;i<BATCH*(s.row+1);i++) change(level,i,step);
        s.change=System.nanoTime()-origin-s.begin;
        s.dirty=dirty(level,s.row);
        lastGame=level.getGameTime();
        if (!server.saveEverything(true,false,false)) throw new AssertionError("trigger");
        s.left=dirty(level,s.row);
    }

    public static void tail(MinecraftServer server) throws IOException {
        if (FORK<0) return;
        if (current!=null) {
            Sample s=current;
            s.finish=System.nanoTime()-origin;
            s.cpu=bean.getCurrentThreadCpuTime()-cpu;
            s.alloc=bean.getCurrentThreadAllocatedBytes()-bytes;
            s.qout=server.getPendingTasksCount();
            var rt=Runtime.getRuntime();
            s.heap=rt.totalMemory()-rt.freeMemory();
            current=null;
            if (s.row>=0 && (s.observed!=1 || s.dirty!=BATCH || s.left!=0 || s.blocked!=0 ||
                    s.serialized<BATCH || s.submitted!=BATCH))
                throw new AssertionError("tick="+s.tick+" dirty="+s.dirty+" blocked="+s.blocked+
                        " left="+s.left+" serialized="+s.serialized+" submitted="+s.submitted);
            if (s.row==ROWS-1 && rate==40) server.tickRateManager().setTickRate(20f);
            if (s.offset==LENGTH-1) {
                checkWindow(server);
                if (phase==RATES.length-1) {
                    checkpoint();
                    System.out.println("FINISHED_19");
                    server.halt(false);
                }
            }
        }
        int t=server.getTickCount()+6-FIRST;
        if (t<0 || t%PERIOD!=0 || t/PERIOD>=RATES.length) return;
        phase=t/PERIOD;
        step=1+(phase+FORK)%RATES.length;
        rate=RATES[step-1];
        System.out.println("WINDOW "+phase+" rate="+rate);
        for (int row=0;row<ROWS;row++)
            if (dirty(server.overworld(),row)!=0) throw new AssertionError("dirty before window "+row);
        if (rate==40) server.tickRateManager().setTickRate(40f);
        if (rate==0) server.tickRateManager().requestGameToSprint(5+ROWS);
    }

    static CompoundTag read(ChunkPos p) throws IOException {
        try (var file=new RandomAccessFile("world/region/r."+(p.x>>5)+"."+(p.z>>5)+".mca","r")) {
            file.seek(((p.x&31)+32*(p.z&31))*4);
            int sector=file.readInt()>>>8;
            if (sector<2) throw new AssertionError("missing sector "+p);
            file.seek(4096L*sector);
            int length=file.readInt()-1;
            if (file.readByte()!=2 || length<=0) throw new AssertionError("expected zlib");
            byte[] bytes=new byte[length];
            file.readFully(bytes);
            try (var in=new DataInputStream(new InflaterInputStream(new ByteArrayInputStream(bytes)))) {
                return NbtIo.read(in);
            }
        }
    }

    static String digest(CompoundTag tag) throws IOException {
        try {
            var md=MessageDigest.getInstance("SHA-256");
            NbtIo.write(tag,new DataOutputStream(new DigestOutputStream(OutputStream.nullOutputStream(),md)));
            return HexFormat.of().formatHex(md.digest());
        } catch (NoSuchAlgorithmException ex) { throw new AssertionError(ex); }
    }


    // No barrier or polling inside the stream. Check settled writes before reusing coordinates.
    static void checkWindow(MinecraftServer server) throws IOException {
        if (writes.size()!=N) throw new AssertionError("unexpected submissions "+writes.size());
        verify(server.overworld(),step);
        Set<ChunkPos> seen=new HashSet<>();
        for (var w:writes) {
            if (w.done==0 || w.failed || w.leave==0 || w.done>ticks.getLast().finish)
                throw new AssertionError("not drained by sample end "+w.pos);
            if (!seen.add(w.pos) || w.pos.z!=200+w.row || w.pos.x<192 || w.pos.x>=224)
                throw new AssertionError("position "+w.pos);
            if (!read(w.pos).equals(w.tag)) throw new AssertionError("disk "+w.pos);
            CompoundTag palettes=new CompoundTag();
            for (var entry:w.tag.getList("sections",Tag.TAG_COMPOUND)) {
                var section=(CompoundTag)entry;
                for (String k:List.of("block_states","biomes"))
                    if (section.contains(k)) palettes.put(k+section.getByte("Y"),section.get(k));
            }
            if (palettes.size()!=48) throw new AssertionError("sections");
            io.append(phase+","+rate+","+w.row+","+w.pos.x+","+w.pos.z+","+w.request+","+w.submit+","+
                      w.enter+","+w.leave+","+w.done+","+digest(w.tag)+","+digest(palettes)+"\n");
        }
        StringBuilder log=new StringBuilder("phase,rate,tick,offset,row,begin,finish,change,save_start,save_end,"+
            "levels,maps,serialize,metadata,file,compress,replace,players,cpu,alloc,heap,qin,qout,dirty,blocked,left,submitted,serialized\n");
        for (var s:ticks) {
            log.append(phase+","+rate+","+s.tick+","+s.offset+","+s.row+","+s.begin+","+s.finish+","+s.change+","+
                       s.saveStart+","+s.saveEnd);
            for (long n:s.costs) log.append(",").append(n);
            log.append(","+s.cpu+","+s.alloc+","+s.heap+","+s.qin+","+s.qout+","+s.dirty+","+s.blocked+","+
                       s.left+","+s.submitted+","+s.serialized+"\n");
        }
        Files.writeString(Path.of("ticks"+phase+".csv"),log);
        Files.writeString(Path.of("writes"+phase+".csv"),io);
        System.out.println("DRAINED "+phase+" writes="+writes.size());
        ticks.clear();
        for (var w:writes) byTag.remove(w.tag);
        writes.clear();
        for (var w:other) if (w.done!=0) byTag.remove(w.tag);
        io.setLength(0);
        io.append("phase,rate,row,x,z,request,submit,enter,leave,done,full,palettes\n");
    }

    static void checkpoint() throws IOException {
        var log=new StringBuilder("tick,triggered,x,z,request,submit,enter,leave,done\n");
        for (var w:other) {
            long until=System.nanoTime()+30_000_000_000L;
            while (w.done==0 && System.nanoTime()<until) java.util.concurrent.locks.LockSupport.parkNanos(100_000);
            if (w.done==0 || w.failed || w.leave==0) throw new AssertionError("background I/O");
            log.append(w.tick+","+w.triggered+","+w.pos.x+","+w.pos.z+","+w.request+","+w.submit+","+
                       w.enter+","+w.leave+","+w.done+"\n");
        }
        Files.writeString(Path.of("other.csv"),log);
        Path world=Path.of("world"), copy=Path.of("checkpoint");
        try (var tree=Files.walk(world)) {
            for (Path p:tree.toList()) {
                if (p.getFileName().toString().equals("session.lock")) continue;
                Path dest=copy.resolve(world.relativize(p));
                if (Files.isDirectory(p)) Files.createDirectories(dest);
                else Files.copy(p,dest);
            }
        }
        Files.writeString(Path.of("verify.txt"),lastGame+","+step);
    }
}
