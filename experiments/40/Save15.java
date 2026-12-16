package research.deadlines;

import com.sun.management.ThreadMXBean;
import it.unimi.dsi.fastutil.longs.Long2LongMap;
import java.io.*;
import java.nio.*;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.CompletableFuture;
import java.util.zip.InflaterInputStream;
import net.minecraft.nbt.*;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.*;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.chunk.LevelChunk;
import static research.deadlines.Barrels.*;

/** Tick18 entry points. Runs only on fresh copies of snapshot 19. */
public final class Save15 {
    static final int PAIR=Integer.getInteger("chronon.pair");
    static final boolean VERIFY=Boolean.getBoolean("chronon.verify");
    static final boolean TRACE=Boolean.getBoolean("chronon.trace");
    static final int FIRST=260,GAP=250,FINISH=FIRST+2*GAP+40;
    static final ThreadMXBean bean=(ThreadMXBean)java.lang.management.ManagementFactory.getThreadMXBean();
    static final int[] version=new int[N];
    static final LevelChunk[] chunks=new LevelChunk[N];
    static final Map<CompoundTag,Write> tags=Collections.synchronizedMap(new IdentityHashMap<>());
    static final List<Write> writes=new ArrayList<>();
    static final Map<CompletableFuture<Void>,Integer> pendingIds=new IdentityHashMap<>();
    static final ThreadLocal<Write> current=new ThreadLocal<>();
    static final List<Tick> ticks=new ArrayList<>();
    static final List<Image> images=new ArrayList<>();
    static long origin,cpu,alloc,lastGame;
    static ChunkMap map;
    static Tick tick;
    static volatile int finished;

    static int slot(ChunkPos p) {
        return p.x<192 || p.x>=224 || p.z<200 || p.z>=216?-1:(p.z-200)*32+p.x-192;
    }
    static int start(int phase) { return (phase+PAIR)%3*140; }
    static long now() { return System.nanoTime()-origin; }
    static void check(boolean ok,String reason) {
        if (!ok) throw new AssertionError(reason);
    }

    static final class Tick {
        int number,phase,row,qin,qout,other,requests,gate,blocked;
        int[] left=new int[3];
        long begin,edited,saved,end,cpu,alloc,heap;
        boolean manual;
        Edit[] edits;
    }
    static final class Edit {
        int slot,version,was,after,tail;
        long at;
    }
    static final class Write {
        int id,slot,tick,manual,version,group,size;
        long requested,returned,queued,entered,begin,end,left;
        volatile long done;
        volatile boolean failed;
        CompoundTag tag;
    }

    public static void gate(ChunkMap m,ChunkPos pos,Long2LongMap deadlines) {
        if (tick==null || m!=map) return;
        int i=slot(pos);
        if (i<0 || version[i]==0 || !chunks[i].isUnsaved()) return;
        tick.gate++;
        if (deadlines.getOrDefault(pos.toLong(),-1L)>System.currentTimeMillis()) tick.blocked++;
    }
    public static void schedule(ChunkPos pos,CompoundTag tag) {
        if (tick==null) return;
        int i=slot(pos);
        if (i<0 || version[i]==0 || tag==null) {
            tick.other++;
            return;
        }
        var w=new Write();
        w.id=writes.size();
        w.slot=i;
        w.tick=tick.number;
        w.manual=tick.manual?1:0;
        w.version=version[i];
        w.tag=tag;
        w.requested=now();
        writes.add(w);
        tags.put(tag,w);
        tick.requests++;
    }
    public static void sent(CompoundTag tag,CompletableFuture<Void> result) {
        var w=tags.get(tag);
        if (w==null) return;
        w.returned=now();
        result.whenComplete((unused,error)->{
            w.failed=error!=null;
            w.done=now();
            synchronized (Save15.class) { finished++; }
        });
    }
    public static void pending(CompoundTag tag,CompletableFuture<Void> inner) {
        var w=tags.get(tag);
        if (w==null) return;
        w.queued=now();
        check(inner!=null,"pending write failed");
        synchronized (pendingIds) {
            w.group=pendingIds.computeIfAbsent(inner,k->pendingIds.size()+1);
        }
    }
    public static void storage(CompoundTag tag,boolean entering) {
        var w=tags.get(tag);
        if (w==null) return;
        if (entering) {
            current.set(w);
            w.entered=now();
        } else {
            w.left=now();
            current.remove();
        }
    }
    public static void file(ChunkPos pos,ByteBuffer buf,boolean entering) {
        var w=current.get();
        if (w==null) return;
        check(slot(pos)==w.slot,"storage key");
        if (entering) {
            check(w.begin==0,"double write");
            w.size=buf.remaining();
            w.begin=now();
        } else w.end=now();
    }

    static int dirty(int i) { return chunks[i].isUnsaved()?1:0; }

    static void inventory(ServerLevel level,boolean finalState) {
        for (int i=0;i<N;i++) {
            var box=barrel(level,i);
            int expected=finalState && i<420?(i%140<20?12:2):0;
            for (int j=0;j<27;j++) {
                var item=box.getItem(j);
                if (j==i%27) check(item.is(Items.COPPER_INGOT) && item.getCount()==1+i%32+expected,"inventory "+i);
                else check(item.isEmpty(),"extra item");
            }
        }
    }

    public static void head(MinecraftServer server) throws IOException {
        int t=server.getTickCount()+1;
        var level=server.overworld();
        if (t==1) {
            load(level,false);
            inventory(level,VERIFY);
            if (VERIFY) {
                check(level.getGameTime()==Long.parseLong(Files.readString(Path.of("time.txt"))),"reload time");
                System.out.println("RELOADED_40 512");
                server.halt(false);
                return;
            }
            for (int i=0;i<N;i++) {
                var p=position(i);
                chunks[i]=level.getChunk(p.x,p.z);
            }
            map=level.getChunkSource().chunkMap;
            origin=System.nanoTime();
        }
        if (VERIFY) return;
        if (t==40) check(server.saveEverything(true,true,true),"prime");
        if (t<FIRST || t>FINISH) return;
        var s=new Tick();
        tick=s;
        s.number=t;
        s.phase=(t-FIRST)/GAP;
        s.row=(t-FIRST)%GAP;
        ticks.add(s);
        s.qin=writes.size()-finished;
        cpu=bean.getCurrentThreadCpuTime();
        alloc=bean.getCurrentThreadAllocatedBytes();
        s.begin=now();
        if (s.row<12) {
            s.edits=new Edit[40];
            for (int j=0;j<40;j++) {
                int i=start(s.phase)+j+(j<20?0:20*(s.row%6));
                var e=s.edits[j]=new Edit();
                e.slot=i;
                e.was=dirty(i);
                e.version=++version[i];
                change(level,i,e.version);
                e.at=now();
                e.after=dirty(i);
                check(e.after==1,"missing dirty flag");
            }
        }
        s.edited=now();
        if ((s.phase>0 && s.row<12) || t==FINISH) {
            if (t==FINISH) lastGame=level.getGameTime();
            s.manual=true;
            boolean flush=s.phase==2;
            check(server.saveEverything(true,flush,flush),"save");
            s.manual=false;
        }
        s.saved=now();
    }

    public static void tail(MinecraftServer server) throws IOException {
        if (VERIFY || tick==null) return;
        var s=tick;
        s.end=now();
        s.cpu=bean.getCurrentThreadCpuTime()-cpu;
        s.alloc=bean.getCurrentThreadAllocatedBytes()-alloc;
        s.qout=writes.size()-finished;
        var rt=Runtime.getRuntime();
        s.heap=rt.totalMemory()-rt.freeMemory();
        if (s.edits!=null) for (var e:s.edits) e.tail=dirty(e.slot);
        for (int p=0;p<3;p++)
            for (int i=start(p);i<start(p)+140;i++)
                if (version[i]>0) s.left[p]+=dirty(i);
        if (s.row==31 || s.row==234 || s.number==FINISH) {
            check(!TRACE || s.qout==0,"unsettled at checkpoint "+s.number);
            long before=now();
            byte[] data=Files.readAllBytes(Path.of("world/region/r.6.6.mca"));
            images.add(new Image(s.number,s.phase,before,now(),data));
        }
        if (s.number==FINISH) {
            inventory(server.overworld(),true);
            dump();
            snapshot(lastGame);
            System.out.println("FINISHED_40 "+writes.size()+" "+images.size());
            server.halt(false);
        }
        tick=null;
    }


    static int captured(CompoundTag tag,int i) {
        var p=block(i);
        for (Tag e:tag.getList("block_entities",10)) {
            var be=(CompoundTag)e;
            if (be.getInt("x")!=p.getX() || be.getInt("y")!=p.getY() || be.getInt("z")!=p.getZ()) continue;
            var items=be.getList("Items",10);
            var stack=items.getCompound(0);
            check(be.getString("id").equals("minecraft:barrel") && items.size()==1 &&
                  stack.getByte("Slot")==i%27 && stack.getString("id").equals("minecraft:copper_ingot"),"stack "+i);
            return stack.getInt("count")-1-i%32;
        }
        throw new AssertionError("missing barrel "+i);
    }

    record Image(int tick,int phase,long before,long after,byte[] data) {
        CompoundTag read(int i) throws IOException {
            var buf=ByteBuffer.wrap(data);
            int p=(buf.getInt((i+256)*4)>>>8)*4096;
            check(p>=8192 && data[p+4]==2,"inline deflate "+i);
            try (var input=new DataInputStream(new InflaterInputStream(
                    new ByteArrayInputStream(data,p+5,buf.getInt(p)-1)))) {
                return NbtIo.read(input);
            }
        }
    }

    static void row(StringBuilder out,long... fields) {
        for (long n:fields) out.append(n).append(',');
        out.setCharAt(out.length()-1,'\n');
    }
    static void dump() throws IOException {
        var timeline=new StringBuilder("tick,phase,row,begin,edited,saved,end,cpu,alloc,heap,qin,qout,requests,other,gate,blocked,left0,left1,left2\n");
        var changes=new StringBuilder("tick,slot,version,was,at,after,tail\n");
        var events=new StringBuilder("id,slot,version,tick,manual,requested,returned,queued,group,entered,begin,end,left,done,size\n");
        var disk=new StringBuilder("tick,phase,before,after,slot,version,last_update\n");
        for (var s:ticks) {
            row(timeline,s.number,s.phase,s.row,s.begin,s.edited,s.saved,s.end,s.cpu,s.alloc,s.heap,
                s.qin,s.qout,s.requests,s.other,s.gate,s.blocked,s.left[0],s.left[1],s.left[2]);
            if (s.edits!=null) for (var e:s.edits)
                row(changes,s.number,e.slot,e.version,e.was,e.at,e.after,e.tail);
        }
        check(!TRACE || !writes.isEmpty(),"missing observations");
        for (var w:writes) {
            check(w.done!=0 && !w.failed && w.group>0 && captured(w.tag,w.slot)==w.version,"write "+w.id);
            row(events,w.id,w.slot,w.version,w.tick,w.manual,w.requested,w.returned,w.queued,w.group,
                w.entered,w.begin,w.end,w.left,w.done,w.size);
        }
        for (var im:images) {
            var last=new Write[N];
            if (TRACE) for (var w:writes) if (w.begin!=0 && w.done<=im.before) last[w.slot]=w;
            boolean all=im.tick==FINISH;
            int from=all?0:start(im.phase);
            for (int i=from;i<(all?N:from+140);i++) {
                var tag=im.read(i);
                int v=captured(tag,i);
                if (TRACE) check(last[i]==null?v==0:tag.equals(last[i].tag),"image "+im.tick+"/"+i);
                if (all) check(v==version[i],"saved version "+i);
                row(disk,im.tick,im.phase,im.before,im.after,i,v,tag.getLong("LastUpdate"));
            }
        }
        Files.writeString(Path.of("ticks.csv"),timeline);
        Files.writeString(Path.of("changes.csv"),changes);
        Files.writeString(Path.of("writes.csv"),events);
        Files.writeString(Path.of("disk.csv"),disk);
    }

    static void snapshot(long time) throws IOException {
        var world=Path.of("world");
        try (var files=Files.walk(world)) {
            for (Path src:files.toList()) {
                if (src.getFileName().toString().equals("session.lock")) continue;
                var dst=Path.of("checkpoint").resolve(world.relativize(src));
                if (Files.isDirectory(src)) Files.createDirectories(dst);
                else Files.copy(src,dst);
            }
        }
        Files.writeString(Path.of("time.txt"),Long.toString(time));
    }
}
