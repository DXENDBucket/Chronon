package research.deadlines;

import com.mojang.serialization.Codec;
import com.mojang.serialization.DataResult;
import com.mojang.serialization.DynamicOps;
import net.minecraft.nbt.*;
import net.minecraft.world.level.chunk.*;
import java.io.*;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.*;

/** Test harness only. The server thread is the sole caller of the mixin handlers. */
public final class Sections {
    enum Mode { RAW, DIRECT, COPY, POOL, REUSE }
    static final Mode LIVE = Mode.valueOf(System.getProperty("chronon.mode", "RAW"));
    static final StringBuilder saved = new StringBuilder("tick,x,z,mode,wall,inside,states,biomes,hits,uniform,hash\n");
    static final List<CompoundTag> retained = new ArrayList<>();
    static final List<String> prefixes = new ArrayList<>();
    static ExecutorService workers;
    static Measure replay;
    static Scope scope;
    // Only used to replace encoder inputs for the mixed local fixture, never for a real save.
    static Map<ChunkAccess, PalettedContainer<?>[]> mixed;

    static final class Measure {
        final Mode mode;
        long snapshot, submit, wait, inside;
        int states, biomes, hits, uniform;
        Measure(Mode mode) { this.mode = mode; }
    }

    static final class Scope {
        final Measure m;
        final LevelChunkSection[] sections;
        final PalettedContainer<?>[] override;
        final ChunkAccess chunk;
        final long begin;
        int index;
        Codec<Object> states;
        IdentityHashMap<Object, Tag> blocks, biomes;
        Tag[] output;
        Scope(Measure m, ChunkAccess chunk) {
            begin = System.nanoTime();
            this.m = m;
            this.chunk = chunk;
            sections = chunk.getSections();
            override = mixed == null ? null : Objects.requireNonNull(mixed.get(chunk));
            if (m.mode == Mode.REUSE) {
                blocks = new IdentityHashMap<>();
                biomes = new IdentityHashMap<>();
            }
        }
    }

    public static void begin(ChunkAccess chunk) {
        if (scope != null) throw new AssertionError("nested serializer");
        if (replay != null) scope = new Scope(replay, chunk);
        else if (Save15.active != null && Save15.target > 0) scope = new Scope(new Measure(LIVE), chunk);
    }

    private static Object single(PalettedContainer<?> p) {
        Object first = p.get(0,0,0);
        return p.maybeHas(other -> other != first) ? null : first;
    }

    private static PalettedContainer<?> snapshot(PalettedContainer<?> p) {
        // SingleValuePalette.copy can alias the original. Recreate a detached single-value container.
        return single(p) != null ? p.recreate() : p.copy();
    }

    private static void encodeRange(PalettedContainer<?>[] input, Tag[] out, Codec<Object> states,
                                    Codec<Object> biomes, int from, int to) {
        for (int i = from; i < to; i++) {
            Codec<Object> codec = (i & 1) == 0 ? states : biomes;
            out[i] = codec.encodeStart(NbtOps.INSTANCE, input[i]).getOrThrow();
        }
    }

    // Once the first pair has supplied the actual codecs, prepare all remaining pairs.
    // Each task owns a contiguous range. Workers never receive the live chunk or its level.
    private static void stage(Scope s, Codec<Object> biomes) {
        long start = System.nanoTime();
        int length = 2 * s.sections.length;
        PalettedContainer<?>[] input = new PalettedContainer<?>[length];
        Tag[] out = new Tag[length];
        for (int j = 1; j < s.sections.length; j++) {
            var section = s.sections[j];
            input[2*j] = snapshot(s.override == null ? section.getStates() : s.override[j]);
            input[2*j+1] = snapshot((PalettedContainer<?>)section.getBiomes());
        }
        Codec<Object> states = s.states;
        long copied = System.nanoTime();
        s.m.snapshot += copied - start;
        if (s.m.mode == Mode.COPY) {
            encodeRange(input, out, states, biomes, 2, length);
        } else {
            CompletableFuture<?>[] jobs = new CompletableFuture<?>[3];
            for (int j = 0; j < jobs.length; j++) {
                int lo = 2 + (length-2)*j/3, hi = 2 + (length-2)*(j+1)/3;
                jobs[j] = CompletableFuture.runAsync(() -> encodeRange(input,out,states,biomes,lo,hi), workers);
            }
            long submitted = System.nanoTime();
            CompletableFuture.allOf(jobs).join();
            long joined = System.nanoTime();
            s.m.submit += submitted - copied;
            s.m.wait += joined - submitted;
        }
        s.output = out;
    }

    public static DataResult<Tag> encode(Codec<Object> codec, DynamicOps<Tag> ops, Object value, int kind) {
        Scope s = scope;
        if (s == null) return codec.encodeStart(ops, value);
        int i = s.index++;
        if ((i & 1) != kind || ops != NbtOps.INSTANCE) throw new AssertionError("codec order");
        if (kind == 0 && s.override != null) value = s.override[i/2];
        Measure m = s.m;
        if (kind == 0) m.states++; else m.biomes++;
        if (m.mode == Mode.RAW) return codec.encodeStart(ops, value);
        long before = System.nanoTime();
        DataResult<Tag> result;
        if (m.mode == Mode.REUSE && value.getClass() == PalettedContainer.class) {
            Object key = single((PalettedContainer<?>)value);
            if (key != null) m.uniform++;
            IdentityHashMap<Object,Tag> cache = kind == 0 ? s.blocks : s.biomes;
            Tag found = key == null ? null : cache.get(key);
            if (found == null) {
                result = codec.encodeStart(ops, value);
                if (key != null) cache.put(key, result.getOrThrow());
            } else {
                m.hits++;
                result = DataResult.success(found.copy());
            }
        } else if (m.mode == Mode.COPY || m.mode == Mode.POOL) {
            if (i == 0) s.states = codec;
            result = i < 2 ? codec.encodeStart(ops, value) : DataResult.success(s.output[i]);
            if (i == 1) stage(s, codec);
        } else result = codec.encodeStart(ops, value);
        m.inside += System.nanoTime() - before;
        return result;
    }

    public static void end(CompoundTag result) {
        Scope s = scope;
        if (s == null) return;
        scope = null;
        if (s.index != s.sections.length*2) throw new AssertionError("missing sections");
        if (replay == null) {
            Measure m = s.m;
            var pos = s.chunk.getPos();
            long elapsed = System.nanoTime() - s.begin;
            prefixes.add(Save15.active.tick+","+pos.x+","+pos.z+","+m.mode+","+elapsed+","+m.inside+","+
                         m.states+","+m.biomes+","+m.hits+","+m.uniform+",");
            retained.add(result);
        }
    }

    static void export() throws IOException {
        if (retained.size()!=16) throw new AssertionError("real chunk count");
        for (int i=0; i<retained.size(); i++)
            saved.append(prefixes.get(i)).append(retained.get(i).hashCode()).append('\n');
        Files.writeString(Path.of("sections.csv"),saved);
    }
}
