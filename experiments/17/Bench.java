package research.deadlines;

import com.sun.management.ThreadMXBean;
import java.io.*;
import java.lang.management.ManagementFactory;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.*;
import net.minecraft.nbt.*;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.chunk.*;
import net.minecraft.world.level.chunk.storage.ChunkSerializer;

public final class Bench {
    static final ThreadMXBean bean=(ThreadMXBean)ManagementFactory.getThreadMXBean();
    static final long[] ids=new long[4];
    static final int fork=Integer.getInteger("chronon.fork");
    static final int cases=25+Terrain.ROWS;
    static final Sections.Mode[] modes=Sections.Mode.values();
    static final StringBuilder log=new StringBuilder(
        "round,position,scene,slot,mode,wall,prepare,submit,wait,main_cpu,worker_cpu,main_alloc,worker_alloc,heap,calls,hits,jobs,copied,fallback,hash\n");

    record Scene(ChunkAccess[] chunks, Map<ChunkAccess,PalettedContainer<?>[]> input, CompoundTag[] golden) {}

    static Scene[] fixtures(ChunkAccess[][] rows) {
        Scene[] scenes=new Scene[cases];
        for (int i=0;i<cases;i++) {
            ChunkAccess[] chunks=rows[i<25 ? 0 : i-25];
            Map<ChunkAccess,PalettedContainer<?>[]> input=null;
            if (i<25) {
                input=new IdentityHashMap<>();
                for (var chunk:chunks) {
                    var values=new PalettedContainer<?>[24];
                    for (int j=0;j<24;j++) {
                        var states=chunk.getSections()[23].getStates().recreate();
                        if (!states.get(0,0,0).isAir()) throw new AssertionError("top");
                        if (j<i) for (int pos=0;pos<4096;pos++) {
                            var block=switch ((pos*13+(pos>>5)+j)&3) {
                                case 0 -> Blocks.STONE;
                                case 1 -> Blocks.GLASS;
                                case 2 -> Blocks.DIRT;
                                default -> Blocks.OAK_PLANKS;
                            };
                            states.set(pos&15,pos>>>8,(pos>>>4)&15,block.defaultBlockState());
                        }
                        if ((Terrain.single(states)==null)!=(j<i)) throw new AssertionError("fixture");
                        values[j]=states;
                    }
                    input.put(chunk,values);
                }
            }
            scenes[i]=new Scene(chunks,input,new CompoundTag[chunks.length]);
        }
        return scenes;
    }

    public static void run(ServerLevel level) throws IOException {
        var rows=Terrain.load(level);
        var scenes=fixtures(rows);
        ids[0]=Thread.currentThread().threadId();
        var pool=(ThreadPoolExecutor)Executors.newFixedThreadPool(3,new ThreadFactory(){
            int i;
            public Thread newThread(Runnable r) {
                Thread t=new Thread(r,"Terrain-"+i);
                t.setDaemon(true);
                ids[++i]=t.threadId();
                return t;
            }
        });
        pool.prestartAllCoreThreads();
        Sections.workers=pool;
        try {
            // Reference before the four-way rotation. Natural controls bypass replay entirely.
            for (Scene scene:scenes) {
                Sections.inputs=scene.input;
                if (scene.input!=null) Sections.replay=new Sections.Measure(Sections.Mode.RAW);
                for (int i=0;i<scene.chunks.length;i++)
                    scene.golden[i]=ChunkSerializer.write(level,scene.chunks[i]);
                Sections.replay=null;
            }
            for (int round=-8;round<24;round++) {
                for (int pos=0;pos<cases;pos++) {
                    int id=Math.floorMod(13*pos+5*round+9*fork,cases);
                    for (int slot=0;slot<4;slot++)
                        measure(level,scenes[id],id,round,pos,slot,modes[Math.floorMod(slot+round+fork+id,4)]);
                }
                if (round%8==7 || round==-1) System.out.println("ROUND "+round);
            }
            Sections.inputs=null;
            for (int z=0;z<rows.length;z++) for (int x=0;x<rows[z].length;x++) {
                if (!scenes[25+z].golden[x].equals(ChunkSerializer.write(level,rows[z][x])))
                    throw new AssertionError("live state changed");
            }
            Files.writeString(Path.of("batches.csv"),log);
        } finally {
            pool.shutdown();
        }
    }

    static long workers(long[] a) {
        for (long v:a) if (v<0) throw new AssertionError("thread counter");
        return a[1]+a[2]+a[3];
    }

    static void measure(ServerLevel level, Scene scene, int id, int round, int pos, int slot, Sections.Mode mode) {
        var m=new Sections.Measure(mode);
        var actual=new CompoundTag[scene.chunks.length];
        Sections.inputs=scene.input;
        Sections.replay=m;
        long[] cpu=bean.getThreadCpuTime(ids), mem=bean.getThreadAllocatedBytes(ids);
        long start=System.nanoTime();
        for (int i=0;i<actual.length;i++) actual[i]=ChunkSerializer.write(level,scene.chunks[i]);
        long wall=System.nanoTime()-start;
        long[] after=bean.getThreadCpuTime(ids), allocated=bean.getThreadAllocatedBytes(ids);
        Sections.replay=null;
        int hash=Arrays.hashCode(actual);
        if (!Arrays.equals(actual,scene.golden) || Sections.scope!=null || m.calls!=48*actual.length)
            throw new AssertionError("NBT mismatch "+id+" "+round+" "+mode);
        if (round==-8) {
            var seen=Collections.newSetFromMap(new IdentityHashMap<Tag,Boolean>());
            for (var root:actual) for (var section:root.getList("sections",Tag.TAG_COMPOUND)) {
                var data=(CompoundTag)section;
                for (String key:List.of("block_states","biomes"))
                    if (data.contains(key) && !seen.add(data.get(key))) throw new AssertionError("shared tag");
            }
        }
        long heap=Runtime.getRuntime().totalMemory()-Runtime.getRuntime().freeMemory();
        log.append(round+","+pos+","+id+","+slot+","+mode+","+wall+","+m.prepare+","+m.submit+","+m.wait+","+
            (after[0]-cpu[0])+","+(workers(after)-workers(cpu))+","+(allocated[0]-mem[0])+","+
            (workers(allocated)-workers(mem))+","+heap+","+m.calls+","+m.hits+","+m.jobs+","+m.copied+","+m.fallback+","+hash+"\n");
    }
}
