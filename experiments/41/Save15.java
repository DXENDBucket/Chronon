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

/** One disposable instance. Observe the host's own entity saves, without suppressing any call. */
public final class Save15 {
    static final int PAIR=Integer.getInteger("chronon.pair");
    static final boolean TRACE=Boolean.getBoolean("chronon.trace");
    static final boolean VERIFY=Boolean.getBoolean("chronon.verify");
    static final String ORDER=new String[]{"032514","415302","254130"}[PAIR];
    static final Path REGION=Path.of("world/entities/r.6.6.mca");
    static final int COUNT=20,FIRST=100,END=285;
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
    static long origin,cpu,alloc;

    static final class Tick {
        int tick,mode,row,changes,requests,qin,qout;
        long begin,edited,saved,end,cpu,alloc,heap,wait0,wait1,waitStart,forced,forceStart;
        int forces;
    }
    static final class Write {
        int id,tick,slot;
        long start,submit,sent,returned,enter,data0,data1,head0,head1,leave,offset;
        volatile long done;
        volatile boolean failed;
        CompoundTag tag;
        byte[] data,header;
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
        if (enter) s.waitStart=now();
        else if (sync) s.wait1+=now()-s.waitStart;
        else s.wait0+=now()-s.waitStart;
    }
    public static void storage(CompoundTag tag,boolean enter) {
        var w=tags.get(tag);
        if (w==null) return;
        if (enter) {
            current.set(w);
            w.enter=now();
        } else {
            w.leave=now();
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
        check(file.getPath().endsWith(REGION),"entity path "+file.getPath());
        byte[] copy=new byte[src.remaining()];
        src.duplicate().get(copy);
        long before=now();
        int n=channel.write(src,pos);
        long after=now();
        check(n==copy.length,"partial write");
        if (pos==0) {
            check(w.data!=null && w.header==null && n==8192,"header");
            w.header=copy;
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

    static int mode(int phase) { return ORDER.charAt(phase)-'0'; }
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
                for (int r=1;r<=12;r++) if (change(mode(5),r,which)) version=r;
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
            Barrels.load(level,false);
            origin=System.nanoTime();
        }
        if (VERIFY) {
            if (t==30) {
                verify(level,true);
                System.out.println("RELOADED_41 512 57");
                server.halt(false);
            }
            return;
        }
        if (t==40 || t==68) {
            verify(level,false);
            check(server.saveEverything(true,true,true),"warm");
        }
        if (t==END) {
            var time=level.getGameTime();
            check(server.saveEverything(true,true,true),"final flush");
            verify(level,true);
            snapshot(time);
            dump();
            System.out.println("FINISHED_41 "+writes.size()+" "+images.size());
            server.halt(false);
            return;
        }
        if (t<80 || t>=92 && t<FIRST || t>END) return;
        boolean natural=t<FIRST;
        int row=natural?t-79:(t-FIRST)%32;
        if (row>24) return;
        var s=new Tick();
        s.tick=t;
        s.row=row;
        s.mode=natural?-1:mode((t-FIRST)/32);
        ticks.add(s);
        active=s;
        s.qin=writes.size()-finished;
        cpu=bean.getCurrentThreadCpuTime();
        alloc=bean.getCurrentThreadAllocatedBytes();
        s.begin=now();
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
        }
    }

    static DataOutputStream gzip(String name) throws IOException {
        return new DataOutputStream(new GZIPOutputStream(new BufferedOutputStream(Files.newOutputStream(Path.of(name)))));
    }
    static void dump() throws IOException {
        var timeline=new StringBuilder("tick,mode,row,changes,begin,edited,saved,end,cpu,alloc,heap,requests,qin,qout,wait0,wait1,forces,forced\n");
        var events=new StringBuilder("id,tick,slot,start,submit,sent,returned,enter,data0,data1,head0,head1,leave,done,offset,size\n");
        for (var s:ticks)
            row(timeline,s.tick,s.mode,s.row,s.changes,s.begin,s.edited,s.saved,s.end,s.cpu,s.alloc,s.heap,
                s.requests,s.qin,s.qout,s.wait0,s.wait1,s.forces,s.forced);
        check(!TRACE || !writes.isEmpty(),"missing trace");
        try (var out=gzip("records.gz")) {
            for (var w:writes) {
                check(w.done!=0 && !w.failed && w.tag!=null,"save failure "+w.id);
                var bytes=new ByteArrayOutputStream();
                NbtIo.write(w.tag,new DataOutputStream(bytes));
                byte[] raw=bytes.toByteArray();
                int n=w.data==null?0:w.data.length;
                row(events,w.id,w.tick,w.slot,w.start,w.submit,w.sent,w.returned,w.enter,w.data0,w.data1,
                    w.head0,w.head1,w.leave,w.done,w.offset,n);
                out.writeInt(raw.length);
                out.write(raw);
                if (n>0) {
                    try (var in=new InflaterInputStream(new ByteArrayInputStream(w.data,5,n-5))) {
                        check(Arrays.equals(raw,in.readAllBytes()),"payload mismatch "+w.id);
                    }
                    out.write(w.data);
                    out.write(w.header);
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
