package research.deadlines;

import com.sun.management.ThreadMXBean;
import java.io.*;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.CompletableFuture;
import java.util.zip.*;
import net.minecraft.nbt.*;
import net.minecraft.network.chat.Component;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.chunk.storage.RegionFile;

/** One disposable instance. One region, three in-process arms. No changes to entity creation or the mailbox. */
public final class Save15 {
    static final int FORK=Integer.getInteger("chronon.fork"),PAIR=FORK/2;
    static final boolean VERIFY=Boolean.getBoolean("chronon.verify");
    static final String ORDER=new String[]{"012","021","102","120","201","210"}[FORK];
    static final Path REGION=Path.of("world/entities/r.6.6.mca");
    static final int COUNT=20,FIRST=100,END=550;
    static final ThreadMXBean bean=(ThreadMXBean)java.lang.management.ManagementFactory.getThreadMXBean();
    static final List<UUID> ids=new ArrayList<>();
    static final Map<UUID,Integer> homes=new HashMap<>();
    static final Map<Long,Integer> index=new HashMap<>();
    static final List<Tick> ticks=new ArrayList<>();
    static final List<Write> writes=new ArrayList<>();
    static final Map<CompoundTag,Write> tags=Collections.synchronizedMap(new IdentityHashMap<>());
    static final ThreadLocal<Write> current=new ThreadLocal<>();
    static final List<Image> images=new ArrayList<>();
    static volatile Tick active;
    static volatile int finished;
    static Object owner;
    static Write submitting;
    static long origin,cpu,alloc,lastGame;

    static final class Tick {
        int tick,mode,arm,row,changes,requests,qin,qout;
        long waitBegin,waitEnd;
        long begin,edited,saved,end,cpu,alloc,heap,wait0,wait1,waitStart,forced,forceStart;
        int forces;
    }
    static final class Write {
        int id,tick,slot,key,old,oldStamp,location,stamp,lo,hi,action;
        boolean overlap;
        volatile boolean newer;
        Write prior;
        Cache43 cache;
        RegionFile region;
        long worker,workerCpu,workerAlloc;
        long start,submit,sent,returned,enter,data0,data1,head0,head1,leave,offset;
        volatile long done;
        volatile boolean failed;
        CompoundTag tag;
        byte[] data;
    }
    record Image(int tick,byte[] bytes) {}

    static void check(boolean ok,String what) {
        if (!ok) throw new AssertionError(what);
    }
    static long now() { return System.nanoTime()-origin; }

    public static void start(Object storage,ChunkPos pos,boolean empty) {
        Integer slot=index.get(pos.toLong());
        if (slot==null) return;
        check(!empty && (owner==null || owner==storage),"unexpected entity storage "+pos);
        owner=storage;
        Tick s=active;
        if (s==null) return;
        check(submitting==null,"nested store");
        var w=new Write();
        w.id=writes.size();
        w.tick=s.tick;
        w.slot=slot;
        writes.add(w);
        s.requests++;
        submitting=w;
        w.start=now();
    }
    public static void submit(ChunkPos pos,CompoundTag tag) {
        var w=submitting;
        if (w==null) return;
        w.submit=now();
        check(tag!=null && index.get(pos.toLong())==w.slot && w.tag==null,"entity tag");
        w.tag=tag;
        Cache43.session.note(w,pos);
        tags.put(tag,w);
    }
    public static void sent(CompletableFuture<Void> future) {
        var w=submitting;
        if (w==null) return;
        w.sent=now();
        future.whenComplete((ok,error)->{
            w.failed=error!=null;
            w.done=now();
            synchronized (Save15.class) { finished++; }
        });
    }
    public static void stop() {
        if (submitting!=null) submitting.returned=now();
        submitting=null;
    }
    public static void waitFor(Object storage,boolean sync,boolean enter) {
        Tick s=active;
        if (s==null || storage!=owner) return;
        if (enter) {
            s.waitStart=now();
            if (sync) s.waitBegin=s.waitStart;
        } else if (sync) {
            s.waitEnd=now();
            s.wait1+=s.waitEnd-s.waitStart;
        }
        else s.wait0+=now()-s.waitStart;
    }
    public static void storage(CompoundTag tag,boolean enter) {
        var w=tags.get(tag);
        if (w==null) return;
        if (enter) {
            current.set(w);
            w.worker=Thread.currentThread().threadId();
            w.workerCpu=bean.getCurrentThreadCpuTime();
            w.workerAlloc=bean.getCurrentThreadAllocatedBytes();
            w.enter=now();
        } else {
            w.leave=now();
            w.workerAlloc=bean.getCurrentThreadAllocatedBytes()-w.workerAlloc;
            w.workerCpu=bean.getCurrentThreadCpuTime()-w.workerCpu;
            w.hi=(int)(net.minecraft.Util.getEpochMillis()/1000L);
            check(w.region!=null,"target route");
            Cache43.sample(w,false);
            w.region=null;
            current.remove();
        }
    }
    public static void force(RegionFile file,boolean enter) {
        Tick s=active;
        if (s==null || !file.getPath().endsWith(REGION)) return;
        if (enter) s.forceStart=now();
        else {
            s.forced+=now()-s.forceStart;
            s.forces++;
        }
    }
    public static int write(RegionFile file,FileChannel channel,ByteBuffer src,long pos) throws IOException {
        var w=current.get();
        if (w==null) return channel.write(src,pos);
        check(w.region==file,"entity path");
        int size=src.remaining();
        byte[] copy=pos==0?null:new byte[size];
        if (copy!=null) src.duplicate().get(copy);
        long before=now();
        int n=channel.write(src,pos);
        long after=now();
        if (n!=size) {
            Cache43.poison(file);
            current.remove();
            throw new IOException("partial write");
        }
        if (pos==0) {
            check(w.head0==0 && n==8192,"header");
            w.head0=before;
            w.head1=after;
        } else {
            check(w.data==null && n>5,"payload");
            w.offset=pos;
            w.data=copy;
            w.data0=before;
            w.data1=after;
        }
        return n;
    }

    // Stable ordering from the snapshot's location table and UUIDs. No entities are created.
    static void lookup() throws IOException {
        byte[] raw=Files.readAllBytes(REGION);
        ByteBuffer buf=ByteBuffer.wrap(raw);
        for (int i=0;i<1024;i++) {
            int p=(buf.getInt(4*i)>>>8)*4096;
            if (p==0) continue;
            check(raw[p+4]==2,"inline deflate");
            try (var in=new DataInputStream(new InflaterInputStream(
                    new ByteArrayInputStream(raw,p+5,buf.getInt(p)-1)))) {
                var tag=NbtIo.read(in);
                int x=192+i%32,z=192+i/32;
                check(Arrays.equals(tag.getIntArray("Position"),new int[]{x,z}),"position");
                int slot=index.size();
                long key=ChunkPos.asLong(x,z);
                index.put(key,slot);
                var members=new ArrayList<UUID>();
                for (Tag item:tag.getList("Entities",10)) {
                    UUID id=((CompoundTag)item).getUUID("UUID");
                    check(homes.put(id,i)==null,"duplicate UUID");
                    members.add(id);
                }
                ids.add(Collections.min(members));
            }
        }
        check(index.size()==COUNT && homes.size()==57,"fixture "+index.size()+" "+homes.size());
    }

    static int mode(int phase) { return (FORK+new int[]{0,1,5,2,4,3}[phase/3])%6; }
    static int arm(int phase) { return (mode(phase)+ORDER.charAt(phase%3)-'0')%3; }
    static boolean change(int mode,int row,int slot) {
        return mode%3==2 || mode%3==1 && slot==(row-1+PAIR*7)%COUNT;
    }
    static Component label(int row) { return row==0?null:Component.literal("chronon41-"+(100+row)); }
    static void verify(ServerLevel level,boolean reload) {
        Barrels.verify(level,0);
        for (var entry:homes.entrySet()) {
            var entity=level.getEntity(entry.getKey());
            check(entity!=null,"entity unavailable "+entry.getValue());
            var pos=entity.chunkPosition();
            check((pos.x-192)+32*(pos.z-192)==entry.getValue(),"moved entity");
            int which=ids.indexOf(entry.getKey()),version=0;
            if (reload && which>=0) {
                for (int r=1;r<=12;r++) if (change(mode(17),r,which)) version=r;
            }
            check(Objects.equals(label(version),entity.getCustomName()),"entity name "+entry.getValue());
        }
    }

    public static void head(MinecraftServer server) throws IOException {
        int t=server.getTickCount()+1;
        var level=server.overworld();
        if (t==1) {
            lookup();
            if (VERIFY) check(level.getGameTime()==Long.parseLong(Files.readString(Path.of("time.txt"))),"reload time");
            origin=System.nanoTime();
            if (!VERIFY) {
                try { Guard43.run(); }
                catch (Exception ex) { throw new IOException("queue contracts",ex); }
            }
            Barrels.load(level,false);
        }
        if (VERIFY) {
            if (t==30) {
                verify(level,true);
                System.out.println("RELOADED_43 512 57");
                server.halt(false);
            }
            return;
        }
        if (t==40 || t==68) {
            verify(level,false);
            check(server.saveEverything(true,true,true),"warm");
        }
        if (t==END) {
            verify(level,true);
            snapshot(lastGame);
            dump();
            System.out.println("FINISHED_43 "+writes.size()+" "+images.size());
            server.halt(false);
            return;
        }
        if (t<70 || t>=76 && t<80 || t>=92 && t<FIRST || t>END) return;
        boolean natural=t>=80 && t<FIRST;
        boolean warm=t<80;
        int row=warm?(t-70)%2:natural?t-79:(t-FIRST)%25;
        int phase=(t-FIRST)/25;
        var s=new Tick();
        s.tick=t;
        s.row=row;
        s.mode=warm?3:natural?-1:mode(phase);
        s.arm=warm?(t-70)/2:natural?0:arm(phase);
        ticks.add(s);
        active=s;
        s.qin=writes.size()-finished;
        cpu=bean.getCurrentThreadCpuTime();
        alloc=bean.getCurrentThreadAllocatedBytes();
        s.begin=now();
        if (row==0 || natural && row==1) Cache43.session=new Cache43(REGION,s.arm);
        if (!natural && row<=12) {
            for (int i=0;i<COUNT;i++) if (row==0 || change(s.mode,row,i)) {
                Entity e=Objects.requireNonNull(level.getEntity(ids.get(i)));
                e.setCustomName(label(row));
                s.changes++;
            }
        }
        s.edited=now();
        if (!natural && row<=12) {
            boolean flush=row==0 || s.mode>=3;
            lastGame=level.getGameTime();
            check(server.saveEverything(true,flush,flush),"save");
        }
        s.saved=now();
    }
    public static void tail(MinecraftServer server) throws IOException {
        Tick s=active;
        if (s==null) return;
        s.end=now();
        s.cpu=bean.getCurrentThreadCpuTime()-cpu;
        s.alloc=bean.getCurrentThreadAllocatedBytes()-alloc;
        var rt=Runtime.getRuntime();
        s.heap=rt.totalMemory()-rt.freeMemory();
        s.qout=writes.size()-finished;
        active=null;
        if (s.row==24) {
            check(s.qout==0,"pending at image");
            images.add(new Image(s.tick,Files.readAllBytes(REGION)));
            Cache43.session=null;
        }
    }

    static DataOutputStream gzip(String name) throws IOException {
        return new DataOutputStream(new GZIPOutputStream(new BufferedOutputStream(Files.newOutputStream(Path.of(name)))));
    }
    static void dump() throws IOException {
        var timeline=new StringBuilder("tick,mode,arm,row,changes,begin,edited,saved,end,cpu,alloc,heap,requests,qin,qout,wait0,wait1,forces,forced,wait_begin,wait_end\n");
        var events=new StringBuilder("id,tick,slot,start,submit,sent,returned,enter,data0,data1,head0,head1,leave,done,offset,size,action,overlap,old,old_stamp,location,stamp,lo,hi,worker,worker_cpu,worker_alloc\n");
        for (var s:ticks)
            row(timeline,s.tick,s.mode,s.arm,s.row,s.changes,s.begin,s.edited,s.saved,s.end,s.cpu,s.alloc,s.heap,
                s.requests,s.qin,s.qout,s.wait0,s.wait1,s.forces,s.forced,s.waitBegin,s.waitEnd);
        check(!writes.isEmpty(),"missing trace");
        try (var out=gzip("records.gz")) {
            for (var w:writes) {
                check(w.done!=0 && !w.failed && w.tag!=null,"save failure "+w.id);
                var bytes=new ByteArrayOutputStream();
                NbtIo.write(w.tag,new DataOutputStream(bytes));
                byte[] raw=bytes.toByteArray();
                int n=w.data==null?0:w.data.length;
                row(events,w.id,w.tick,w.slot,w.start,w.submit,w.sent,w.returned,w.enter,w.data0,w.data1,
                    w.head0,w.head1,w.leave,w.done,w.offset,n,w.action,w.overlap?1:0,w.old,w.oldStamp,
                    w.location,w.stamp,w.lo,w.hi,w.worker,w.workerCpu,w.workerAlloc);
                out.writeInt(raw.length);
                out.write(raw);
                if (n>0) {
                    try (var in=new InflaterInputStream(new ByteArrayInputStream(w.data,5,n-5))) {
                        check(Arrays.equals(raw,in.readAllBytes()),"payload mismatch "+w.id);
                    }
                    out.write(w.data);
                }
            }
        }
        try (var out=gzip("images.gz")) {
            for (var im:images) {
                out.writeInt(im.tick);
                out.writeInt(im.bytes.length);
                out.write(im.bytes);
            }
        }
        Files.writeString(Path.of("ticks.csv"),timeline);
        Files.writeString(Path.of("writes.csv"),events);
    }
    static void row(StringBuilder out,long... fields) {
        for (long n:fields) out.append(n).append(',');
        out.setCharAt(out.length()-1,'\n');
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
