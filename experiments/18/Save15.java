package research.deadlines;

import com.sun.management.ThreadMXBean;
import it.unimi.dsi.fastutil.longs.Long2LongMap;
import net.minecraft.core.BlockPos;
import net.minecraft.nbt.*;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.*;
import net.minecraft.world.Container;
import net.minecraft.world.item.*;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.chunk.LevelChunk;
import net.minecraft.world.level.chunk.storage.ChunkSerializer;
import java.io.*;
import java.lang.management.ManagementFactory;
import java.nio.file.*;
import java.security.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.zip.InflaterInputStream;

/** Implements the experiment 15 clock callbacks in this isolated probe only. */
public final class Save15 {
    static final int N=32, ORIGIN=208;
    static final int stage=Integer.getInteger("chronon.stage"), fork=Integer.getInteger("chronon.fork");
    static final Sections.Mode mode=Sections.Mode.valueOf(System.getProperty("chronon.mode"));
    static final ThreadMXBean bean=(ThreadMXBean)ManagementFactory.getThreadMXBean();
    static final LevelChunk[] chunks=new LevelChunk[N];
    static final CompoundTag[] golden=new CompoundTag[N];
    static final CompoundTag[] current=new CompoundTag[N];
    static final Map<CompoundTag,Write> pending=Collections.synchronizedMap(new IdentityHashMap<>());
    static final List<Write> writes=new ArrayList<>();
    static final long[] parts=new long[8], starts=new long[8];
    static final int[] calls=new int[8];
    static final StringBuilder local=new StringBuilder("round,slot,mode,wall,cpu,alloc,heap,calls,blocks,biomes,scans\n");
    static final Sections.Batch live=new Sections.Batch(mode);
    static ChunkMap map;
    static boolean measuring,active,ready;
    static long begin,end,tick,start,cpu,alloc,load,setup,warm,game,encodeBytes,memStart,initialSave;
    static int qin,dirty,blocked,observed;

    static class Write {
        ChunkPos pos;
        CompoundTag tag;
        long request,submit;
        volatile long enter,leave,done;
        volatile boolean failed;
    }

    static int index(ChunkPos pos) {
        int x=pos.x-ORIGIN,z=pos.z-ORIGIN;
        return x<0 || x>=8 || z<0 || z>=4 ? -1 : z*8+x;
    }

    public static void observe(ChunkMap m,Long2LongMap times) {
        if (!active || m!=map) return;
        observed++;
        long now=System.currentTimeMillis();
        for (var c:chunks) {
            if (c.isUnsaved()) dirty++;
            if (times.getOrDefault(c.getPos().toLong(),-1L)>now) blocked++;
        }
    }
    public static void begin(MinecraftServer server,boolean quiet,boolean flush,boolean force) {
        if (!measuring) return;
        if (active || !quiet || flush || force) throw new AssertionError("save flags");
        active=true;
        begin=System.nanoTime();
    }
    public static void end(boolean ok) {
        if (!active) return;
        end=System.nanoTime();
        active=false;
        if (!ok) throw new AssertionError("save failed");
    }
    public static void enter(int id) {
        if (!active) return;
        if (id==2) memStart=bean.getCurrentThreadAllocatedBytes();
        starts[id]=System.nanoTime();
    }
    public static void leave(int id) {
        if (!active) return;
        parts[id]+=System.nanoTime()-starts[id];
        calls[id]++;
        if (id==2) encodeBytes+=bean.getCurrentThreadAllocatedBytes()-memStart;
    }
    public static void schedule(ChunkPos pos,CompoundTag tag) {
        if (!active) return;
        Write w=new Write();
        w.tag=tag;
        w.pos=pos;
        writes.add(w);
        pending.put(tag,w);
        w.request=System.nanoTime();
    }
    public static void submitted(CompoundTag tag,CompletableFuture<Void> future) {
        if (!active) return;
        Write w=pending.get(tag);
        w.submit=System.nanoTime();
        future.whenComplete((ignored,err)->{
            w.failed=err!=null;
            w.done=System.nanoTime();
        });
    }
    public static void storage(CompoundTag tag,boolean entering) {
        Write w=pending.get(tag);
        if (w==null) return;
        if (entering) w.enter=System.nanoTime(); else w.leave=System.nanoTime();
    }

    static void inventory(ServerLevel level,int count,boolean write) {
        for (int i=0;i<N;i++) {
            BlockPos p=new BlockPos((ORIGIN+i%8)*16+6,-64,(ORIGIN+i/8)*16+6);
            if (write && stage==0 && (!level.getBlockState(p).is(Blocks.BEDROCK) || !level.setBlock(p,Blocks.BARREL.defaultBlockState(),3)))
                throw new AssertionError("setup "+p);
            if (!level.getBlockState(p).is(Blocks.BARREL)) throw new AssertionError("missing "+p);
            Container c=(Container)Objects.requireNonNull(level.getBlockEntity(p));
            if (write) c.setItem(i%27,new ItemStack(Items.COPPER_INGOT,i+count));
            for (int j=0;j<27;j++) {
                var stack=c.getItem(j);
                if (j==i%27 ? !stack.is(Items.COPPER_INGOT) || stack.getCount()!=i+count : !stack.isEmpty())
                    throw new AssertionError("slot "+p+" "+j);
            }
        }
    }

    static long heap() { return Runtime.getRuntime().totalMemory()-Runtime.getRuntime().freeMemory(); }

    static void replay(ServerLevel level) {
        CompoundTag[] result=new CompoundTag[N];
        for (int i=0;i<N;i++) golden[i]=ChunkSerializer.write(level,chunks[i]);
        var modes=Sections.Mode.values();
        for (int round=-6;round<12;round++) for (int slot=0;slot<3;slot++) {
            var batch=new Sections.Batch(modes[Math.floorMod(round+slot+fork,3)]);
            Sections.batch=batch;
            long bytes=bean.getCurrentThreadAllocatedBytes(), cpu0=bean.getCurrentThreadCpuTime(), t=System.nanoTime();
            for (int i=0;i<N;i++) result[i]=ChunkSerializer.write(level,chunks[i]);
            long wall=System.nanoTime()-t, used=bean.getCurrentThreadCpuTime()-cpu0;
            long allocated=bean.getCurrentThreadAllocatedBytes()-bytes;
            Sections.batch=null;
            if (!Arrays.equals(result,golden) || batch.calls!=48*N)
                throw new AssertionError("local NBT "+batch.mode+" "+Arrays.mismatch(result,golden));
            local.append(round+","+slot+","+batch.mode+","+wall+","+used+","+allocated+","+heap()+","+
                         batch.calls+","+batch.blocks+","+batch.biomes+","+batch.scans+"\n");
        }
    }

    public static void head(MinecraftServer server) throws IOException {
        var level=server.overworld();
        if (server.getTickCount()==0) {
            if (level.getSeed()!=1002026L) throw new AssertionError("seed");
            if (stage>0 && level.getGameTime()!=Long.parseLong(Files.readString(Path.of("time.txt"))))
                throw new AssertionError("game time");
            if (stage==2) {
                inventory(level,2,false);
                System.out.println("VERIFIED_18");
                server.halt(false);
            }
        }
        if (!ready) return;
        ready=false;
        // The host may finish lighting between tick 62 and tick 63. Refresh the
        // unmodified reference before starting the clock, without yielding the thread.
        for (int i=0;i<N;i++) current[i]=ChunkSerializer.write(level,chunks[i]);
        qin=server.getPendingTasksCount();
        game=level.getGameTime();
        alloc=bean.getCurrentThreadAllocatedBytes();
        cpu=bean.getCurrentThreadCpuTime();
        start=System.nanoTime();
        measuring=true;
        Sections.batch=live;
        if (!server.saveEverything(true,false,false)) throw new AssertionError("save");
        Sections.batch=null;
        measuring=false;
    }

    public static void tail(MinecraftServer server) throws IOException {
        if (stage==2) return;
        if (start!=0) {
            tick=System.nanoTime();
            long used=bean.getCurrentThreadCpuTime()-cpu, allocated=bean.getCurrentThreadAllocatedBytes()-alloc;
            export(server,used,allocated);
            System.out.println("SAVED_18");
            server.halt(false);
            return;
        }
        if (server.getTickCount()==60) {
            long t=System.nanoTime();
            if (!server.saveEverything(true,false,false)) throw new AssertionError("priming");
            initialSave=System.nanoTime()-t;
        }
        if (server.getTickCount()!=62) return;
        var level=server.overworld();
        map=level.getChunkSource().chunkMap;
        long t=System.nanoTime();
        for (int i=0;i<N;i++) chunks[i]=level.getChunk(ORIGIN+i%8,ORIGIN+i/8);
        load=System.nanoTime()-t;
        t=System.nanoTime();
        if (stage==1) inventory(level,1,false);
        inventory(level,stage+1,true);
        setup=System.nanoTime()-t;
        t=System.nanoTime();
        replay(level);
        warm=System.nanoTime()-t;
        Sections.targetNs=Sections.targetBytes=0;
        ready=true;
    }

    static CompoundTag read(ChunkPos p) throws IOException {
        try (var file=new RandomAccessFile("checkpoint/region/r."+(p.x>>5)+"."+(p.z>>5)+".mca","r")) {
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

    static CompoundTag withoutLight(CompoundTag root) {
        var copy=root.copy();
        for (var entry:copy.getList("sections",Tag.TAG_COMPOUND)) {
            var section=(CompoundTag)entry;
            section.remove("SkyLight");
            section.remove("BlockLight");
        }
        return copy;
    }

    static void export(MinecraftServer server,long used,long allocated) throws IOException {
        int qout=server.getPendingTasksCount();
        long peak=heap();
        System.out.println("MEASURED_18 dirty="+dirty+" blocked="+blocked+" writes="+writes.size()+" calls="+live.calls);
        if (observed!=1 || dirty!=N || blocked!=0 || live.calls!=48*N || writes.size()!=calls[2])
            throw new AssertionError("workload");
        for (Write w:writes) {
            while (w.done==0 && System.nanoTime()-tick<30_000_000_000L) java.util.concurrent.locks.LockSupport.parkNanos(100_000);
            if (w.done==0 || w.failed || w.leave==0) throw new AssertionError("I/O");
        }
        Path world=Path.of("world"), copy=Path.of("checkpoint");
        try (var tree=Files.walk(world)) {
            for (Path p:tree.toList()) {
                if (p.getFileName().toString().equals("session.lock")) continue;
                Path dest=copy.resolve(world.relativize(p));
                if (Files.isDirectory(p)) Files.createDirectories(dest);
                else Files.copy(p,dest);
            }
        }
        StringBuilder io=new StringBuilder("x,z,request,submit,enter,leave,done,full,palettes,light_changed\n");
        Set<Integer> seen=new HashSet<>();
        for (Write w:writes) {
            int i=index(w.pos);
            if (i>=0 && !seen.add(i)) throw new AssertionError("duplicate "+w.pos);
            if (i>=0 && !w.tag.equals(current[i])) {
                Set<String> diff=new TreeSet<>(w.tag.getAllKeys());
                diff.addAll(current[i].getAllKeys());
                diff.removeIf(k->Objects.equals(w.tag.get(k),current[i].get(k)));
                var a=current[i].getList("sections",Tag.TAG_COMPOUND);
                var b=w.tag.getList("sections",Tag.TAG_COMPOUND);
                for (int j=0;j<Math.max(a.size(),b.size());j++) {
                    var x=a.getCompound(j);
                    var y=b.getCompound(j);
                    if (x.equals(y)) continue;
                    var fields=new TreeSet<>(x.getAllKeys());
                    fields.addAll(y.getAllKeys());
                    fields.removeIf(k->Objects.equals(x.get(k),y.get(k)));
                    System.out.println("difference "+j+" "+fields);
                }
                throw new AssertionError("submitted NBT "+w.pos+" "+diff);
            }
            boolean changed=i>=0 && !current[i].equals(golden[i]);
            if (changed && !withoutLight(current[i]).equals(withoutLight(golden[i])))
                throw new AssertionError("non-light change before save "+w.pos);
            if (!read(w.pos).equals(w.tag)) throw new AssertionError("disk "+w.pos);
            CompoundTag palettes=new CompoundTag();
            for (var section:w.tag.getList("sections",Tag.TAG_COMPOUND)) {
                var s=(CompoundTag)section;
                for (String k:List.of("block_states","biomes"))
                    if (s.contains(k)) palettes.put(k+s.getByte("Y"),s.get(k));
            }
            if (i>=0 && palettes.size()!=48) throw new AssertionError("sections");
            io.append(w.pos.x+","+w.pos.z+","+(w.request-begin)+","+(w.submit-begin)+","+(w.enter-begin)+","+
                      (w.leave-begin)+","+(w.done-begin)+","+digest(w.tag)+","+digest(palettes)+","+(changed?1:0)+"\n");
        }
        if (seen.size()!=N) throw new AssertionError("missing targets");
        Files.writeString(Path.of("time.txt"),Long.toString(game));
        Files.writeString(Path.of("writes.csv"),io);
        Files.writeString(Path.of("local.csv"),local);
        Files.writeString(Path.of("tick.csv"),
            "tick,game,prime,load,setup,warm,wall,save,levels,maps,serialize,metadata,file,compress,replace,players,"+
            "cpu,alloc,encode_alloc,heap,qin,qout,dirty,blocked,calls,blocks,biomes,return_gap,target_ns,target_bytes\n"+
            server.getTickCount()+","+game+","+initialSave+","+load+","+setup+","+warm+","+(tick-start)+","+(end-begin)+","+
            parts[0]+","+parts[1]+","+parts[2]+","+parts[3]+","+parts[4]+","+parts[5]+","+parts[6]+","+parts[7]+","+
            used+","+allocated+","+encodeBytes+","+peak+","+qin+","+qout+","+dirty+","+blocked+","+live.calls+","+
            live.blocks+","+live.biomes+","+(tick-end)+","+Sections.targetNs+","+Sections.targetBytes+"\n");
    }
}
