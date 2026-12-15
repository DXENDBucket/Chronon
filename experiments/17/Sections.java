package research.deadlines;

import com.mojang.serialization.*;
import net.minecraft.nbt.*;
import net.minecraft.world.level.chunk.*;
import java.util.*;
import java.util.concurrent.*;

/** Only active during local, checked replays. No background chunk or level access. */
public final class Sections {
    enum Mode { RAW, REUSE, POOL, HYBRID }
    static ExecutorService workers;
    static Measure replay;
    static Scope scope;
    static Map<ChunkAccess,PalettedContainer<?>[]> inputs;

    static final class Measure {
        final Mode mode;
        long prepare, submit, wait;
        int calls, hits, jobs, copied, fallback;
        Measure(Mode mode) { this.mode=mode; }
    }

    static final class Scope {
        final Measure m;
        final LevelChunkSection[] sections;
        final PalettedContainer<?>[] override;
        int index;
        Codec<Object> states;
        IdentityHashMap<Object,Tag> blocks, biomes;
        Tag[] output;
        Scope(Measure m, ChunkAccess chunk) {
            this.m=m;
            sections=chunk.getSections();
            override=inputs==null ? null : Objects.requireNonNull(inputs.get(chunk));
            if (m.mode==Mode.REUSE || m.mode==Mode.HYBRID) {
                blocks=new IdentityHashMap<>();
                biomes=new IdentityHashMap<>();
            }
        }
        PalettedContainer<?> block(int j) {
            return override==null ? sections[j].getStates() : override[j];
        }
    }

    public static void begin(ChunkAccess chunk) {
        if (replay==null) return;
        if (scope!=null) throw new AssertionError("nested write");
        scope=new Scope(replay,chunk);
    }

    private static DataResult<Tag> reuse(Scope s, Codec<Object> codec, Object value, int kind, Object key) {
        if (key==null) return codec.encodeStart(NbtOps.INSTANCE,value);
        var cache=kind==0 ? s.blocks : s.biomes;
        Tag found=cache.get(key);
        if (found!=null) {
            s.m.hits++;
            return DataResult.success(found.copy());
        }
        var result=codec.encodeStart(NbtOps.INSTANCE,value);
        cache.put(key,result.getOrThrow());
        return result;
    }

    private static PalettedContainer<?> snapshot(PalettedContainer<?> p) {
        return Terrain.single(p)==null ? p.copy() : p.recreate();
    }

    // No Scope capture. Only detached inputs and disjoint output slots escape to workers.
    private static CompletableFuture<Void> dispatch(Measure m, Codec<Object> blocks, Codec<Object> biomes,
            PalettedContainer<?>[] values, int[] slots, int n, Tag[] out) {
        int tasks=Math.min(3,n);
        CompletableFuture<?>[] jobs=new CompletableFuture<?>[tasks];
        for (int t=0;t<tasks;t++) {
            int lo=n*t/tasks, hi=n*(t+1)/tasks;
            jobs[t]=CompletableFuture.runAsync(()->{
                for (int i=lo;i<hi;i++) {
                    int k=slots[i];
                    var codec=(k&1)==0 ? blocks : biomes;
                    out[k]=codec.encodeStart(NbtOps.INSTANCE,values[i]).getOrThrow();
                }
            },workers);
        }
        m.jobs+=tasks;
        m.copied+=n;
        return CompletableFuture.allOf(jobs);
    }

    private static void join(Measure m, CompletableFuture<Void> jobs) {
        long t=System.nanoTime();
        jobs.join();
        m.wait+=System.nanoTime()-t;
    }

    // Same partition as experiment 16. First block and biome remain local.
    private static void pool(Scope s, Codec<Object> biomes) {
        long start=System.nanoTime();
        int n=s.sections.length*2-2;
        var values=new PalettedContainer<?>[n];
        int[] slots=new int[n];
        s.output=new Tag[n+2];
        for (int i=0;i<n;i++) {
            slots[i]=i+2;
            int j=(i+2)/2;
            values[i]=snapshot((i&1)==0 ? s.block(j) : (PalettedContainer<?>)s.sections[j].getBiomes());
        }
        long ready=System.nanoTime();
        s.m.prepare+=ready-start;
        var jobs=dispatch(s.m,s.states,biomes,values,slots,n,s.output);
        s.m.submit+=System.nanoTime()-ready;
        join(s.m,jobs);
    }

    // First block supplies the codec. Leave biomes in the host loop.
    private static void hybrid(Scope s, Codec<Object> codec) {
        long start=System.nanoTime();
        int size=s.sections.length, n=0;
        int[] slots=new int[size];
        Object[] keys=new Object[size];
        for (int j=0;j<size;j++) {
            var p=s.block(j);
            if (p.getClass()!=PalettedContainer.class) {
                s.m.fallback++;
                s.m.prepare+=System.nanoTime()-start;
                return;
            }
            keys[j]=Terrain.single(p);
            if (keys[j]==null) slots[n++]=2*j;
        }
        if (n<2) {
            s.m.fallback++;
            s.m.prepare+=System.nanoTime()-start;
            return;
        }
        var values=new PalettedContainer<?>[n];
        for (int i=0;i<n;i++) values[i]=s.block(slots[i]/2).copy();
        s.output=new Tag[2*size];
        long ready=System.nanoTime();
        s.m.prepare+=ready-start;
        var jobs=dispatch(s.m,codec,null,values,slots,n,s.output);
        s.m.submit+=System.nanoTime()-ready;
        try {
            for (int j=0;j<size;j++) if (keys[j]!=null)
                s.output[2*j]=reuse(s,codec,s.block(j),0,keys[j]).getOrThrow();
        } finally {
            join(s.m,jobs);
        }
    }

    public static DataResult<Tag> encode(Codec<Object> codec, DynamicOps<Tag> ops, Object value, int kind) {
        Scope s=scope;
        if (s==null) return codec.encodeStart(ops,value);
        int i=s.index++;
        if ((i&1)!=kind || ops!=NbtOps.INSTANCE) throw new AssertionError("codec order");
        if (kind==0 && s.override!=null) value=s.override[i/2];
        s.m.calls++;
        switch(s.m.mode) {
            case RAW: return codec.encodeStart(ops,value);
            case POOL:
                if (i==0) s.states=codec;
                if (i>=2) return DataResult.success(Objects.requireNonNull(s.output[i]));
                var result=codec.encodeStart(ops,value);
                if (i==1) pool(s,codec);
                return result;
            case HYBRID:
                if (i==0) hybrid(s,codec);
                if (kind==0 && s.output!=null) return DataResult.success(Objects.requireNonNull(s.output[i]));
            case REUSE:
                Object key=value.getClass()==PalettedContainer.class ? Terrain.single((PalettedContainer<?>)value) : null;
                return reuse(s,codec,value,kind,key);
            default: throw new AssertionError();
        }
    }

    public static void end(CompoundTag result) {
        if (scope==null) return;
        if (scope.index!=scope.sections.length*2) throw new AssertionError("incomplete");
        scope=null;
    }
}
