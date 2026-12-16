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
    static final int FIRST=260, PERIOD=250, LENGTH=72, COUNT=12;
    // Negative size means bursts with the same two-tick input as +24.
    static final int WINDOWS=6;
    static final boolean EXPERIMENT=Boolean.getBoolean("chronon.precompress");
    static final ThreadLocal<Write> worker=new ThreadLocal<>();

    static int size(int fork,int window) {
        return (window+fork)%2==0 ? 40 : -24;
    }

    // Every permutation once per workload. Each phase gets each mode twice.
    static int mode(int fork,int window) {
        int index=window/2+2*(window%2);
        return Math.floorMod(fork/2+(fork%2==0 ? index : -index),3);
    }

    static int width(int row) {
        return size>0 ? size : row%2==0 ? 40 : 8;
    }

    static int target(int fork,int window,int row,int j) {
        int size=size(fork,window);
        int k=80*(row/2)+(row%2==0 ? 0 : size>0 ? size : 40)+j;
        int z=k%ROWS;
        return z*BATCH+(5*(k/ROWS)+3*z+8*fork)%BATCH;
    }

    static void verifyInventory(ServerLevel level,int fork,int windows) {
        int[] steps=new int[N];
        for (int p=0;p<windows;p++) {
            int n=size(fork,p);
            for (int pair=0;pair<COUNT/2;pair++)
                for (int j=0;j<2*Math.abs(n);j++) steps[target(fork,p,2*pair,j)]=p+1;
        }
        for (int i=0;i<N;i++) {
            var c=barrel(level,i);
            for (int j=0;j<27;j++) {
                var stack=c.getItem(j);
                if (j==i%27 ? !stack.is(net.minecraft.world.item.Items.COPPER_INGOT) ||
                        stack.getCount()!=1+i%BATCH+steps[i] : !stack.isEmpty())
                    throw new AssertionError("inventory "+i+" slot "+j);
            }
        }
    }
    static final ThreadMXBean bean=(ThreadMXBean)java.lang.management.ManagementFactory.getThreadMXBean();
    static final List<java.lang.management.GarbageCollectorMXBean> collectors=
        java.lang.management.ManagementFactory.getGarbageCollectorMXBeans();

    static long gcMillis() {
        long t=0;
        for (var gc:collectors) t+=gc.getCollectionTime();
        return t;
    }

    static final Map<CompoundTag,Write> byTag=Collections.synchronizedMap(new IdentityHashMap<>());
    static final List<Write> writes=new ArrayList<>();
    static final List<Write> other=new ArrayList<>();
    static final List<Sample> ticks=new ArrayList<>();
    static final StringBuilder io=new StringBuilder("phase,size,row,x,z,request,submit,offer_begin,offer_end,offer_cpu,offer_alloc,write_cpu,write_alloc,enter,file_start,file_stop,leave,done,zlib,full,palettes\n");
    static ChunkMap map;
    static Sample current;
    static int phase, size;
    static long origin, bytes, cpu, lastGame;
    static boolean active;

    static class Sample {
        int tick, offset, row=-1, qin, qout, observed, dirty, blocked, left, submitted, serialized;
        long begin, finish, saveStart, saveEnd, change, cpu, alloc, heap;
        long gc,waited,blockedMs;
        final long[] starts=new long[8], costs=new long[8];
    }

    static class Write {
        CompoundTag tag;
        ChunkPos pos;
        int row, tick, triggered;
        long request,submit;
        long offerBegin,offerEnd,offerCpu,offerAlloc,writeCpu,writeAlloc;
        volatile long enter,fileStart,fileStop,leave,done;
        int zlib;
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
        for (int j=0;j<width(row);j++) {
            var p=position(target(FORK,phase,row,j));
            if (level.getChunkSource().getChunkNow(p.x,p.z).isUnsaved()) n++;
        }
        return n;
    }

    public static void observe(ChunkMap m,Long2LongMap times) {
        if (!active || map!=m) return;
        current.observed++;
        long now=System.currentTimeMillis();
        for (int j=0;j<width(current.row);j++)
            if (times.getOrDefault(position(target(FORK,phase,current.row,j)).toLong(),-1L)>now) current.blocked++;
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

    // IOWorker may switch carrier threads across tasks. Sample inside each invocation.
    public static void mailbox(CompoundTag tag,boolean entering) {
        Write w=byTag.get(tag);
        if (w==null) return;
        if (entering) {
            if (w.offerBegin!=0) throw new AssertionError("duplicate registration");
            w.offerAlloc=bean.getCurrentThreadAllocatedBytes();
            w.offerCpu=bean.getCurrentThreadCpuTime();
            w.offerBegin=System.nanoTime()-origin;
        } else {
            w.offerEnd=System.nanoTime()-origin;
            w.offerCpu=bean.getCurrentThreadCpuTime()-w.offerCpu;
            w.offerAlloc=bean.getCurrentThreadAllocatedBytes()-w.offerAlloc;
        }
    }

    public static void storage(CompoundTag tag,boolean entering) {
        Write w=byTag.get(tag);
        if (w==null) return;
        if (entering) {
            if (worker.get()!=null) throw new AssertionError("nested write");
            worker.set(w);
            w.writeAlloc=bean.getCurrentThreadAllocatedBytes();
            w.writeCpu=bean.getCurrentThreadCpuTime();
            w.enter=System.nanoTime()-origin;
        } else {
            w.leave=System.nanoTime()-origin;
            w.writeCpu=bean.getCurrentThreadCpuTime()-w.writeCpu;
            w.writeAlloc=bean.getCurrentThreadAllocatedBytes()-w.writeAlloc;
            worker.remove();
            if (!(w.enter<=w.fileStart && w.fileStart<=w.fileStop && w.fileStop<=w.leave))
                throw new AssertionError("incomplete file trace");
        }
    }

    public static void file(ChunkPos pos,boolean entering) {
        Write w=worker.get();
        if (w==null) return;
        if (!pos.equals(w.pos)) throw new AssertionError("file coordinate");
        if (entering) {
            if (w.fileStart!=0) throw new AssertionError("duplicate write");
            w.fileStart=System.nanoTime()-origin;
        } else w.fileStop=System.nanoTime()-origin;
    }

    public static void head(MinecraftServer server) throws IOException {
        int tick=server.getTickCount()+1;
        var level=server.overworld();
        if (FORK<0) {
            if (tick==1) {
                var expected=Files.readString(Path.of("verify.txt")).split(",");
                if (level.getGameTime()!=Long.parseLong(expected[0])) throw new AssertionError("game time");
                load(level,false);
                if (-1-FORK!=Integer.parseInt(expected[1])) throw new AssertionError("fork");
                verifyInventory(level,-1-FORK,WINDOWS);
                System.out.println("CHECKED_23");
                server.halt(false);
            }
            return;
        }
        if (tick==1) {
            bean.setThreadContentionMonitoringEnabled(true);
            Prep.init();
            Prep.testing=true;
            try {
                for (int mode=0;mode<=(EXPERIMENT?2:0);mode++) {
                    Prep.reset(mode);
                    Contracts.run();
                    if (mode!=0 && (Prep.used.get()==0 || Prep.merged.get()==0 || Prep.oversized.get()==0 ||
                        Prep.invalid.get()==0 || Prep.rejected.get()==0 || Prep.full.get()==0))
                        throw new AssertionError("missing fallback coverage");
                    Prep.finish(-1-3*mode,0);
                    Overwrite.runCases(mode);
                }
            } catch (Exception ex) { throw new IOException("contracts",ex); }
            Prep.testing=false;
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
        if (offset<COUNT) s.row=offset;
        current=s;
        ticks.add(s);
        s.qin=server.getPendingTasksCount();
        var info=bean.getThreadInfo(Thread.currentThread().threadId());
        s.waited=info.getWaitedTime();
        s.blockedMs=info.getBlockedTime();
        s.gc=gcMillis();
        bytes=bean.getCurrentThreadAllocatedBytes();
        cpu=bean.getCurrentThreadCpuTime();
        s.begin=System.nanoTime()-origin;
        if (s.row<0) return;
        for (int j=0;j<width(s.row);j++) change(level,target(FORK,phase,s.row,j),phase+1);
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
            s.gc=gcMillis()-s.gc;
            var info=bean.getThreadInfo(Thread.currentThread().threadId());
            s.waited=info.getWaitedTime()-s.waited;
            s.blockedMs=info.getBlockedTime()-s.blockedMs;
            s.qout=server.getPendingTasksCount();
            var rt=Runtime.getRuntime();
            s.heap=rt.totalMemory()-rt.freeMemory();
            current=null;
            if (s.row>=0 && (s.observed!=1 || s.dirty!=width(s.row) || s.left!=0 || s.blocked!=0 ||
                    s.serialized<width(s.row) || s.submitted!=width(s.row)))
                throw new AssertionError("tick="+s.tick+" dirty="+s.dirty+" blocked="+s.blocked+
                        " left="+s.left+" serialized="+s.serialized+" submitted="+s.submitted);
            if (s.offset==LENGTH-1) {
                checkWindow(server);
                Prep.finish(phase,size);
                if (phase==WINDOWS-1) {
                    for (int n=1;n<=2;n++) Prep.pools[n].service.close();
                    checkpoint();
                    System.out.println("FINISHED_23");
                    server.halt(false);
                }
            }
        }
        int t=server.getTickCount()+6-FIRST;
        if (t<0 || t%PERIOD!=0 || t/PERIOD>=WINDOWS) return;
        phase=t/PERIOD;
        size=size(FORK,phase);
        Prep.reset(EXPERIMENT ? mode(FORK,phase) : 0);
        System.out.println("WINDOW "+phase+" size="+size+" threads="+Prep.mode);
        for (int row=0;row<COUNT;row++)
            if (dirty(server.overworld(),row)!=0) throw new AssertionError("dirty before window "+row);
    }

    static CompoundTag read(Write w) throws IOException {
        ChunkPos p=w.pos;
        try (var file=new RandomAccessFile("world/region/r."+(p.x>>5)+"."+(p.z>>5)+".mca","r")) {
            file.seek(((p.x&31)+32*(p.z&31))*4);
            int sector=file.readInt()>>>8;
            if (sector<2) throw new AssertionError("missing sector "+p);
            file.seek(4096L*sector);
            int length=file.readInt()-1;
            if (file.readByte()!=2 || length<=0) throw new AssertionError("expected zlib");
            w.zlib=length;
            byte[] bytes=new byte[length];
            file.readFully(bytes);
            var reference=new ByteArrayOutputStream();
            var version=net.minecraft.world.level.chunk.storage.RegionFileVersion.VERSION_DEFLATE;
            try (var data=new DataOutputStream(version.wrap(reference))) { NbtIo.write(w.tag,data); }
            if (!Arrays.equals(reference.toByteArray(),bytes)) throw new AssertionError("payload "+p);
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
        if (writes.size()!=COUNT*Math.abs(size)) throw new AssertionError("unexpected submissions "+writes.size());
        verifyInventory(server.overworld(),FORK,phase+1);
        if (Prep.offered.get()!=(Prep.enabled ? writes.size() : 0))
            throw new AssertionError("wrong worker "+Prep.offered.get()+" vs "+writes.size());
        var planned=new HashMap<ChunkPos,Integer>();
        for (int row=0;row<COUNT;row++)
            for (int j=0;j<width(row);j++)
                planned.put(position(target(FORK,phase,row,j)),row);
        Set<ChunkPos> seen=new HashSet<>();
        for (var w:writes) {
            if (w.done==0 || w.failed || w.leave==0 || w.done>ticks.getLast().finish)
                throw new AssertionError("not drained by sample end "+w.pos);
            if (!(w.request<=w.offerBegin && w.offerBegin<=w.offerEnd && w.offerEnd<=w.enter))
                throw new AssertionError("missing mailbox timing");
            if (!seen.add(w.pos) || planned.getOrDefault(w.pos,-1)!=w.row)
                throw new AssertionError("position "+w.pos);
            if (!read(w).equals(w.tag)) throw new AssertionError("disk "+w.pos);
            CompoundTag palettes=new CompoundTag();
            for (var entry:w.tag.getList("sections",Tag.TAG_COMPOUND)) {
                var section=(CompoundTag)entry;
                for (String k:List.of("block_states","biomes"))
                    if (section.contains(k)) palettes.put(k+section.getByte("Y"),section.get(k));
            }
            if (palettes.size()!=48) throw new AssertionError("sections");
            io.append(phase+","+size+","+w.row+","+w.pos.x+","+w.pos.z+","+w.request+","+w.submit+","+
                      w.offerBegin+","+w.offerEnd+","+w.offerCpu+","+w.offerAlloc+","+w.writeCpu+","+w.writeAlloc+","+
                      w.enter+","+w.fileStart+","+w.fileStop+","+w.leave+","+w.done+","+w.zlib+","+digest(w.tag)+","+digest(palettes)+"\n");
        }
        StringBuilder log=new StringBuilder("phase,size,tick,offset,row,begin,finish,change,save_start,save_end,"+
            "levels,maps,serialize,metadata,file,compress,replace,players,cpu,alloc,heap,qin,qout,dirty,blocked,left,submitted,serialized,gc_ms,waited_ms,blocked_ms\n");
        for (var s:ticks) {
            log.append(phase+","+size+","+s.tick+","+s.offset+","+s.row+","+s.begin+","+s.finish+","+s.change+","+
                       s.saveStart+","+s.saveEnd);
            for (long n:s.costs) log.append(",").append(n);
            log.append(","+s.cpu+","+s.alloc+","+s.heap+","+s.qin+","+s.qout+","+s.dirty+","+s.blocked+","+
                       s.left+","+s.submitted+","+s.serialized+","+
                       s.gc+","+s.waited+","+s.blockedMs+"\n");
        }
        Files.writeString(Path.of("ticks"+phase+".csv"),log);
        Files.writeString(Path.of("writes"+phase+".csv"),io);
        System.out.println("DRAINED "+phase+" writes="+writes.size());
        ticks.clear();
        for (var w:writes) byTag.remove(w.tag);
        writes.clear();
        for (var w:other) if (w.done!=0) byTag.remove(w.tag);
        io.setLength(0);
        io.append("phase,size,row,x,z,request,submit,offer_begin,offer_end,offer_cpu,offer_alloc,write_cpu,write_alloc,enter,file_start,file_stop,leave,done,zlib,full,palettes\n");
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
        Files.writeString(Path.of("verify.txt"),lastGame+","+FORK);
    }
}
