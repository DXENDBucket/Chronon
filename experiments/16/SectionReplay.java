package research.deadlines;

import com.sun.management.ThreadMXBean;
import java.io.IOException;
import java.lang.management.ManagementFactory;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.*;
import net.minecraft.nbt.*;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.chunk.*;
import net.minecraft.world.level.chunk.storage.ChunkSerializer;

/** After the pre-shutdown checkpoint has been verified. Nothing here is submitted for saving. */
final class SectionReplay {
    static final ThreadMXBean bean = (ThreadMXBean)ManagementFactory.getThreadMXBean();
    static final long[] ids = new long[4];
    static final StringBuilder log = new StringBuilder(
        "fixture,n,round,slot,mode,wall,inside,snapshot,submit,wait,main_cpu,worker_cpu,main_alloc,worker_alloc,heap,states,biomes,uniform,hits,hash\n");

    static void run(ServerLevel level) throws IOException {
        ids[0] = Thread.currentThread().threadId();
        var pool = (ThreadPoolExecutor)Executors.newFixedThreadPool(3, new ThreadFactory() {
            int i;
            public Thread newThread(Runnable r) {
                Thread t = new Thread(r, "Section-"+i);
                t.setDaemon(true);
                ids[++i] = t.threadId();
                return t;
            }
        });
        pool.prestartAllCoreThreads();
        Sections.workers = pool;
        try {
            for (int fixture=0; fixture<2; fixture++) for (int n : new int[]{1,3,12}) {
                ChunkAccess[] chunks = new ChunkAccess[n];
                Sections.mixed = fixture==0 ? null : new IdentityHashMap<>();
                int base = n==1 ? 0 : n==3 ? 1 : 4;
                for (int j=0; j<n; j++) {
                    chunks[j] = level.getChunk((base+j)%4, (base+j)/4);
                    if (fixture==1) Sections.mixed.put(chunks[j], varied(chunks[j]));
                }
                bench(level,chunks,fixture);
                Sections.mixed = null;
            }
            Files.writeString(Path.of("local.csv"), log);
        } finally {
            pool.shutdown();
            Sections.workers = null;
        }
    }

    static PalettedContainer<?>[] varied(ChunkAccess chunk) {
        var src = chunk.getSections();
        var out = new PalettedContainer<?>[src.length];
        for (int j=0; j<src.length; j++) {
            var states = src[j].getStates().recreate();
            for (int i=0; i<4096; i++) {
                var block = switch ((i*13 + (i>>5) + j) & 3) {
                    case 0 -> Blocks.STONE;
                    case 1 -> Blocks.GLASS;
                    case 2 -> Blocks.DIRT;
                    default -> Blocks.OAK_PLANKS;
                };
                states.set(i&15, i>>>8, (i>>>4)&15, block.defaultBlockState());
            }
            out[j] = states;
        }
        return out;
    }

    static long sum(long[] a) {
        if (a[0]<0 || a[1]<0 || a[2]<0 || a[3]<0) throw new AssertionError("thread counter");
        return a[1]+a[2]+a[3];
    }

    static void bench(ServerLevel level, ChunkAccess[] chunks, int fixture) {
        int n = chunks.length;
        var modes = Sections.Mode.values();
        CompoundTag[] golden = new CompoundTag[n], actual = new CompoundTag[n];
        // RAW still substitutes the local mixed input, but uses the game's original encoding.
        Sections.replay = new Sections.Measure(Sections.Mode.RAW);
        for (int i=0;i<n;i++) golden[i] = ChunkSerializer.write(level,chunks[i]);
        Sections.replay = null;
        int hash = Arrays.hashCode(golden);
        for (int round=-10; round<40; round++) for (int slot=0; slot<modes.length; slot++) {
            var mode = modes[Math.floorMod(slot+round+Server13.FORK, modes.length)];
            var m = new Sections.Measure(mode);
            Sections.replay = m;
            long[] cpu = bean.getThreadCpuTime(ids), mem = bean.getThreadAllocatedBytes(ids);
            long start = System.nanoTime();
            for (int i=0;i<n;i++) actual[i] = ChunkSerializer.write(level,chunks[i]);
            long wall = System.nanoTime()-start;
            long[] after = bean.getThreadCpuTime(ids), allocated = bean.getThreadAllocatedBytes(ids);
            Sections.replay = null;
            if (!Arrays.equals(actual,golden) || hash!=Arrays.hashCode(golden))
                throw new AssertionError("NBT mismatch "+fixture+" "+n+" "+round+" "+mode);
            if (round==-10 && mode==Sections.Mode.REUSE) {
                // Every returned section must own both mutable tags.
                var seen = Collections.newSetFromMap(new IdentityHashMap<Tag,Boolean>());
                for (var root : actual) for (var section : root.getList("sections",Tag.TAG_COMPOUND)) {
                    var data = (CompoundTag)section;
                    for (String key : List.of("block_states","biomes")) {
                        if (data.contains(key) && !seen.add(data.get(key))) throw new AssertionError("shared tag");
                    }
                }
            }
            long heap = Runtime.getRuntime().totalMemory()-Runtime.getRuntime().freeMemory();
            log.append(fixture+","+n+","+round+","+slot+","+mode+","+wall+","+m.inside+","+m.snapshot+","+
                       m.submit+","+m.wait+","+(after[0]-cpu[0])+","+(sum(after)-sum(cpu))+","+
                       (allocated[0]-mem[0])+","+(sum(allocated)-sum(mem))+","+heap+","+
                       m.states+","+m.biomes+","+m.uniform+","+m.hits+","+hash+"\n");
        }
    }
}
