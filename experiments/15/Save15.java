package research.deadlines;

import net.minecraft.core.BlockPos;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ChunkMap;
import it.unimi.dsi.fastutil.longs.Long2LongMap;
import net.minecraft.world.Container;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.block.Blocks;
import java.io.*;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.CompletableFuture;

/** Only loaded in a temporary test server. Do not change the autosave countdown or wait on its futures. */
public final class Save15 {
    static final int[][] ORDER = {{1,3,12},{12,3,1},{3,12,1},{1,12,3},{12,1,3},{3,1,12}};
    static final int[] TICKS = {6000,12000,20000,28000,36000,44000};
    static final long[] ends = new long[60000];
    static final List<Event> events = new ArrayList<>();
    static final Map<CompoundTag, Write> writes = Collections.synchronizedMap(new IdentityHashMap<>());
    public static final boolean RELOAD = Boolean.getBoolean("chronon.reload");
    static Event active;
    static int target = -1;
    static long setup, lastTime, seed;
    static boolean verified;
    static ChunkMap overworld;
    static Long2LongMap cooldowns;
    static long idle, remaining;
    static int cooling;

    public static void observe(ChunkMap map, Long2LongMap times) {
        if (map == overworld) cooldowns = times;
    }

    static long key(int i) {
        return ChunkPos.asLong(i % 4, i / 4);
    }

    static void before(MinecraftServer server) {
        if (server.getTickCount() != 19999) return;
        long now = System.currentTimeMillis();
        for (int i=0; i<16; i++) {
            long left = cooldowns.getOrDefault(key(i), -1L) - now;
            if (left > 0) cooling++;
            remaining = Math.max(remaining, left);
        }
        // Fixture barrier between observations. Do not clear or shorten any cooldown.
        if (remaining > 0 && !Boolean.getBoolean("chronon.noWait")) {
            long start = System.nanoTime();
            try { Thread.sleep(remaining + 50); }
            catch (InterruptedException e) { throw new IllegalStateException(e); }
            idle = System.nanoTime() - start;
        }
    }

    static final class Event {
        final long[] parts = new long[8], starts = new long[8];
        final int[] calls = new int[8];
        final List<Write> chunks = new ArrayList<>();
        long begin, end, prepare, gameTime;
        int tick, expected, dirty, blocked;
    }

    static final class Write {
        int x, z;
        long start, submitted;
        volatile long entered, left, done;
        volatile boolean error;
    }

    public static void begin(MinecraftServer server, boolean quiet, boolean flush, boolean force) {
        if (RELOAD || Server13.finished != 0 || !Server13.active) return;
        if (active != null || !quiet || flush || force) throw new AssertionError("unexpected save");
        Event e = new Event();
        overworld = server.overworld().getChunkSource().chunkMap;
        if (cooldowns != null) {
            long now = System.currentTimeMillis();
            for (int i=0; i<16; i++) {
                if (server.overworld().getChunkSource().getChunkNow(i%4, i/4).isUnsaved()) {
                    e.dirty++;
                    if (cooldowns.getOrDefault(key(i), -1L) > now) e.blocked++;
                }
            }
        } else e.dirty = e.blocked = -1;
        e.tick = server.getTickCount();
        e.gameTime = server.overworld().getGameTime();
        e.expected = target;
        e.prepare = setup;
        events.add(e);
        active = e;
        e.begin = System.nanoTime();
    }

    public static void end(boolean ok) {
        if (active == null) return;
        active.end = System.nanoTime();
        active = null;
        if (!ok) throw new AssertionError("save failed");
    }

    public static void enter(int id) {
        if (active != null) active.starts[id] = System.nanoTime();
    }

    public static void leave(int id) {
        if (active != null) {
            long elapsed = System.nanoTime() - active.starts[id];
            active.parts[id] += elapsed;
            active.calls[id]++;
        }
    }

    public static void schedule(ChunkPos pos, CompoundTag tag) {
        if (active == null) return;
        Write w = new Write();
        w.x = pos.x;
        w.z = pos.z;
        active.chunks.add(w);
        writes.put(tag, w);
        w.start = System.nanoTime();
    }

    public static void submitted(CompoundTag tag, CompletableFuture<Void> future) {
        if (active == null) return;
        Write w = writes.get(tag);
        w.submitted = System.nanoTime();
        future.whenComplete((ignored, err) -> {
            w.error = err != null;
            w.done = System.nanoTime();
        });
    }

    public static void storage(CompoundTag tag, boolean entering) {
        Write w = writes.get(tag);
        if (w != null) {
            if (entering) w.entered = System.nanoTime();
            else w.left = System.nanoTime();
        }
    }

    // Twelve barrels in 1, 3 or 12 disjoint, already forced chunks.
    static BlockPos position(int count, int i) {
        int chunk = (count == 1 ? 0 : count == 3 ? 1 : 4) + i % count;
        return new BlockPos(16 * (chunk % 4) + 2 + i / count, -59, 16 * (chunk / 4) + 5);
    }

    static void barrels(ServerLevel level, int count, boolean check) {
        for (int i = 0; i < 12; i++) {
            BlockPos p = position(count, i);
            if (!check) {
                if (level.getChunkSource().getChunkNow(p.getX() >> 4, p.getZ() >> 4) == null
                        || !level.isEmptyBlock(p) || !level.setBlock(p, Blocks.BARREL.defaultBlockState(), 3))
                    throw new AssertionError("setup " + p);
            }
            if (!level.getBlockState(p).is(Blocks.BARREL)) throw new AssertionError("missing " + p);
            Container c = (Container)Objects.requireNonNull(level.getBlockEntity(p));
            if (!check) c.setItem(i, new ItemStack(Items.COPPER_INGOT, 1 + i));
            for (int j = 0; j < c.getContainerSize(); j++) {
                ItemStack stack = c.getItem(j);
                if (j == i ? !stack.is(Items.COPPER_INGOT) || stack.getCount() != 1 + i : !stack.isEmpty())
                    throw new AssertionError("inventory " + p + " slot " + j);
            }
        }
    }

    // Called at the return hook, before the wall timer stops. Natural saves remain inside tickServer.
    static void extra(MinecraftServer server) {
        int tick = server.getTickCount();
        if (tick < 12000 || tick > 44000 || (tick - 12000) % 8000 != 0) return;
        int i = (tick - 12000) / 8000;
        target = (i == 0 || i == 4) ? 0 : ORDER[Server13.FORK][i-1];
        ServerLevel level = server.overworld();
        long before = System.nanoTime();
        if (target > 0) barrels(level, target, false);
        setup = System.nanoTime() - before;
        if (!server.saveEverything(true, false, false)) throw new AssertionError("extra");
        lastTime = level.getGameTime();
        seed = level.getSeed();
        target = -1;
        setup = 0;
    }

    static void export() throws IOException {
        if (events.size() != TICKS.length) throw new AssertionError("wrong number of saves " + events.size());
        try (var log = Files.newBufferedWriter(Path.of("events.csv"));
             var io = Files.newBufferedWriter(Path.of("writes.csv"))) {
            log.write("tick,target,prepare,save,levels,maps,serialize,metadata,file,compress,replace,players,dimensions,serialized,submitted,return_gap,game_time,dirty,blocked,cooling_before,remaining_ms,fixture_wait\n");
            io.write("tick,x,z,request,submitted,worker_start,worker_end,complete,complete_by_tick\n");
            for (int i = 0; i < events.size(); i++) {
                Event e = events.get(i);
                if (e.tick != TICKS[i]) throw new AssertionError("save order");
                StringJoiner s = new StringJoiner(",");
                for (long n : new long[]{e.tick,e.expected,e.prepare,e.end-e.begin}) s.add(""+n);
                for (long n : e.parts) s.add(""+n);
                for (long n : new long[]{e.calls[0],e.calls[2],e.chunks.size(),ends[e.tick]-e.end,e.gameTime})
                    s.add(""+n);
                log.write(s+","+e.dirty+","+e.blocked+","+(e.tick==20000 ?
                        cooling+","+remaining+","+idle : "0,0,0")+"\n");
                for (Write w : e.chunks) {
                    if (w.done == 0 || w.error || w.left == 0) throw new AssertionError("unfinished write");
                    int t = e.tick;
                    while (t < ends.length && ends[t] < w.done) t++;
                    if (t == ends.length) throw new AssertionError("work beyond run");
                    io.write(e.tick+","+w.x+","+w.z+","+(w.start-e.begin)+","+(w.submitted-e.begin)+","+
                            (w.entered-e.begin)+","+(w.left-e.begin)+","+(w.done-e.begin)+","+t+"\n");
                }
            }
        }
        // Copy before normal shutdown can resave the world. Never open the original installation's world.
        Path world = Path.of("world"), copy = Path.of("checkpoint");
        try (var tree = Files.walk(world)) {
            for (Path p : tree.toList()) {
                if (p.getFileName().toString().equals("session.lock")) continue;
                Path dest = copy.resolve(world.relativize(p));
                if (Files.isDirectory(p)) Files.createDirectories(dest);
                else Files.copy(p, dest);
            }
        }
        Files.writeString(Path.of("expected.txt"), lastTime+" "+seed);
    }

    public static void reload(MinecraftServer server) {
        if (verified) return;
        verified = true;
        try {
            String[] expected = Files.readString(Path.of("expected.txt")).split(" ");
            ServerLevel level = server.overworld();
            if (level.getGameTime() != Long.parseLong(expected[0]) || level.getSeed() != Long.parseLong(expected[1]))
                throw new AssertionError("level.dat " + level.getGameTime() + " " + expected[0]);
            for (int n : new int[]{1,3,12}) barrels(level, n, true);
            System.out.println("RELOAD_OK gameTime="+level.getGameTime()+" barrels=36");
            server.halt(false);
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }
}
