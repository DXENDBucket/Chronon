package research.deadlines;

import com.mojang.serialization.*;
import net.minecraft.nbt.*;
import net.minecraft.world.level.chunk.*;
import java.util.IdentityHashMap;

/** Experiment 16 redirect targets. Only the selected chunks can use the candidate. */
public final class Sections {
    enum Mode { RAW, REUSE, EXACT }
    static class Batch {
        final Mode mode;
        int calls, blocks, biomes, scans;
        Batch(Mode mode) { this.mode=mode; }
    }
    static Batch batch;
    static boolean target;
    static int index;
    static long start, alloc, targetNs, targetBytes;
    static IdentityHashMap<Object,Tag> blocks, biomes;

    public static void begin(ChunkAccess chunk) {
        if (batch==null) return;
        if (target) throw new AssertionError("nested write");
        target=Save15.index(chunk.getPos())>=0;
        if (!target) return;
        start=System.nanoTime();
        alloc=Save15.bean.getCurrentThreadAllocatedBytes();
        index=0;
        if (batch.mode!=Mode.RAW) {
            blocks=new IdentityHashMap<>();
            biomes=new IdentityHashMap<>();
        }
    }

    static Object precise(PalettedContainer<?> p) {
        Object key=p.get(0,0,0);
        for (int i=1;i<64;i++) if (p.get(i&3,i>>>4,(i>>>2)&3)!=key) return null;
        return key;
    }

    public static DataResult<Tag> encode(Codec<Object> codec, DynamicOps<Tag> ops, Object value, int kind) {
        if (!target) return codec.encodeStart(ops,value);
        if ((index++&1)!=kind || ops!=NbtOps.INSTANCE) throw new AssertionError("order");
        batch.calls++;
        if (batch.mode==Mode.RAW || value.getClass()!=PalettedContainer.class)
            return codec.encodeStart(ops,value);
        var p=(PalettedContainer<?>)value;
        Object key=Terrain.single(p);
        if (key==null && kind==1 && batch.mode==Mode.EXACT) {
            batch.scans++;
            key=precise(p);
        }
        if (key==null) return codec.encodeStart(ops,value);
        var table=kind==0 ? blocks : biomes;
        Tag cached=table.get(key);
        if (cached==null) {
            var result=codec.encodeStart(ops,value);
            table.put(key,result.getOrThrow());
            return result;
        }
        if (kind==0) batch.blocks++; else batch.biomes++;
        return DataResult.success(cached.copy());
    }

    public static void end(CompoundTag result) {
        if (!target) return;
        if (index!=48) throw new AssertionError("section count");
        blocks=biomes=null;
        targetBytes+=Save15.bean.getCurrentThreadAllocatedBytes()-alloc;
        targetNs+=System.nanoTime()-start;
        target=false;
    }
}
