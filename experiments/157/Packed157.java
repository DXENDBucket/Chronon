package research.line;

import java.io.*;
import java.nio.file.Path;
import java.util.*;
import java.util.concurrent.atomic.AtomicInteger;
import net.minecraft.core.BlockPos;
import net.minecraft.nbt.*;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.chunk.ChunkAccess;
import static research.line.Bench49.*;

/** Only for the closed, equal-input, full-plane fixture. One native exemplar per role per cut.
 * No live server reference crosses the hand-off. All NBT bytes exist before write() returns to ChunkMap. */
public final class Packed157 {
    public interface Binding { void chronon$attach(List<Tag> tags); }

    private static final class Entries extends AbstractList<Tag> {
        private byte[] bytes;
        private ListTag expanded;
        private final int count;

        Entries(byte[] b,int n) { bytes=b; count=n; }
        private ListTag load() {
            if (expanded==null) {
                try (var stream=new DataInputStream(new ByteArrayInputStream(bytes))) {
                    var decoded=ListTag.TYPE.load(stream,NbtAccounter.unlimitedHeap());
                    check(decoded.size()==count && stream.read()==-1,"bad boundary");
                    expanded=decoded;
                    bytes=null;
                    decodes.incrementAndGet();
                } catch (IOException e) { throw new UncheckedIOException(e); }
            }
            return expanded;
        }
        public int size() { return expanded==null?count:expanded.size(); }
        public Tag get(int i) { return load().get(i); }
        public Tag set(int i,Tag v) { return load().set(i,v); }
        public void add(int i,Tag v) { load().add(i,v); }
        public Tag remove(int i) { return load().remove(i); }
        public void clear() { load().clear(); }
    }
    private static final class Frozen extends ListTag {
        private final Entries entries;
        Frozen(byte[] bytes,int count) {
            entries=new Entries(bytes,count);
            ((Binding)(Object)this).chronon$attach(entries);
        }
        @Override public void write(DataOutput out) throws IOException {
            if (entries.bytes==null) super.write(out);
            else out.write(entries.bytes);
        }
    }

    // Use the map's actual traversal order and Tag.write for every field, including data components.
    private static final class Pattern {
        final byte[] body;
        final int x,y,z,slots;
        Pattern(CompoundTag value) throws IOException {
            var buffer=new ByteArrayOutputStream();
            var out=new DataOutputStream(buffer);
            int a=-1,b=-1,c=-1;
            for (String key:value.getAllKeys()) {
                Tag tag=value.get(key);
                out.writeByte(tag.getId());
                out.writeUTF(key);
                if (tag instanceof IntTag) switch(key) {
                    case "x" -> a=buffer.size();
                    case "y" -> b=buffer.size();
                    case "z" -> c=buffer.size();
                }
                tag.write(out);
            }
            out.writeByte(0);
            check(Math.min(a,Math.min(b,c))>=0,"coordinates");
            x=a; y=b; z=c; body=buffer.toByteArray();
            slots=value.getList("Items",Tag.TAG_COMPOUND).size();
        }
        void emit(byte[] data,int offset,BlockPos p) {
            System.arraycopy(body,0,data,offset,body.length);
            put(data,offset+x,p.getX()); put(data,offset+y,p.getY()); put(data,offset+z,p.getZ());
        }
    }

    private static void put(byte[] data,int i,int v) {
        data[i]=(byte)(v>>>24); data[i+1]=(byte)(v>>>16); data[i+2]=(byte)(v>>>8); data[i+3]=(byte)v;
    }
    static final AtomicInteger decodes=new AtomicInteger();
    static int packed,records,logical,output,compared,probes;
    static long payload,allocated,threadNs,sectionNs;
    private static long bytes0,cpu0,start157;
    private static ServerLevel world;
    private static Frozen pending;
    private static final CompoundTag snapshots=new CompoundTag();
    static void reset() {
        packed=records=logical=output=compared=probes=0;
        payload=allocated=threadNs=sectionNs=0;
    }
    static void open(ServerLevel w) {
        check(world==null && pending==null,"overlap");
        world=w;
        if (METER157) {
            bytes0=bean.getCurrentThreadAllocatedBytes();
            cpu0=bean.getCurrentThreadCpuTime();
        }
    }
    static void close() {
        if (METER157) {
            threadNs+=bean.getCurrentThreadCpuTime()-cpu0;
            allocated+=bean.getCurrentThreadAllocatedBytes()-bytes0;
        }
        world=null;
        pending=null;
    }

    public static Set<BlockPos> capture(ChunkAccess chunk) {
        if (!Cut128.inside()) return chunk.getBlockEntitiesPos();
        if (METER157) start157=System.nanoTime();
        var positions=chunk.getBlockEntitiesPos();
        if (!PACK157 || !Sink141.active() || !Epoch67.live() || Stream152.running || Phase103.serving)
            return positions;
        int n=live/CHUNKS157;
        if (positions.size()!=4*n) return positions;
        try {
            pending=encode(chunk,positions,n);
            return Set.of();
        } catch (IOException e) { throw new UncheckedIOException(e); }
    }
    public static Tag attach(Tag fallback) {
        if (!Cut128.inside()) return fallback;
        if (METER157) sectionNs+=System.nanoTime()-start157;
        if (pending==null) return fallback;
        check(fallback instanceof ListTag list && list.isEmpty(),"occupied");
        var result=pending;
        pending=null;
        return result;
    }

    private static Frozen encode(ChunkAccess chunk,Set<BlockPos> positions,int n) throws IOException {
        int base=pos[0].getY()-1;
        var types=new Pattern[4];
        int have=0;
        var registry=world.registryAccess();
        for (var p:positions) {
            int role=(p.getY()-base)%5;
            check(role>=0 && role<4,"unknown role");
            if (types[role]==null) {
                types[role]=new Pattern(chunk.getBlockEntityNbtForSaving(p,registry));
                if (++have==4) break;
            }
        }
        check(have==4,"incomplete layout");
        int size=0;
        for (Pattern t:types) size=Math.addExact(size,t.body.length);
        byte[] data=new byte[Math.addExact(5,Math.multiplyExact(size,n))];
        data[0]=Tag.TAG_COMPOUND;
        put(data,1,4*n);
        int[] counts=new int[4];
        int at=5;
        var cp=chunk.getPos();
        ListTag ref=SHADOW157?new ListTag():null;
        for (var p:positions) {
            int v=p.getY()-base;
            int role=v%5;
            check(v>=0 && v<5*(n/64) && role<4 && ((p.getX()|p.getZ())&1)==0 &&
                  (p.getX()>>4)==cp.x && (p.getZ()>>4)==cp.z,"non-layout position");
            Pattern t=types[role];
            counts[role]++;
            t.emit(data,at,p);
            at+=t.body.length;
            if (ref!=null) ref.add(chunk.getBlockEntityNbtForSaving(p,registry));
        }
        for (int count:counts) check(count==n,"role count");
        check(at==data.length,"bad block entity span");
        if (ref!=null) {
            var original=new ByteArrayOutputStream();
            ref.write(new DataOutputStream(original));
            check(Arrays.equals(data,original.toByteArray()),"wire difference at "+step+" "+cp);
            compared+=ref.size();
            var twin=new Frozen(data,4*n);
            var clone=twin.copy();
            check(ref.equals(clone) && clone.equals(twin),"native read");
            var last=twin.getCompound(0);
            int z=last.getInt("z");
            last.putInt("z",-100);
            check(!ref.equals(twin) && clone.equals(ref) && clone.getCompound(0).getInt("z")==z,"mutable alias");
            var changed=new ByteArrayOutputStream();
            twin.write(new DataOutputStream(changed));
            check(!Arrays.equals(data,changed.toByteArray()),"mutation ignored");
        }
        packed++;
        records+=4*n;
        output+=n*types[0].slots;
        for (Pattern t:types) logical+=n*t.slots;
        payload+=data.length;
        return new Frozen(data,4*n);
    }

    static void probe(ServerLevel level) {
        if (!SHADOW157) return;
        switch (step) {
            case 0,8,15,16,17,496,503,504,511,512,520,528,1016,1024,1032 -> {
                var tag=Cut128.encode(level,level.getChunk(0,0));
                check(tag.get("block_entities") instanceof Frozen,"missed witness");
                snapshots.put("k"+step,tag.get("block_entities"));
                probes++;
            }
        }
    }
    static void finish() throws IOException {
        if (SHADOW157) NbtIo.writeCompressed(snapshots,Path.of("boundary.dat"));
    }
}
