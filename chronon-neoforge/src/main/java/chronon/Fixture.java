package chronon;

import chronon.core.Sensors;
import chronon.bridge.BatchBridge;
import java.util.*;
import java.util.function.Predicate;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.decoration.ArmorStand;
import net.minecraft.world.phys.AABB;

/** Explicit, read-only sensors in a closed fixture. No replacement of arbitrary Level queries. */
final class Fixture implements Predicate<Entity> {
    private final ServerLevel world;
    private final ArmorStand[] actors;
    private final AABB[] boxes;
    private final Sensors<Entity> index;
    private final BatchBridge batch;
    private final List<Sensors<Entity>.Slot> slots = new ArrayList<>();
    private final Random rng = new Random(100);
    private final boolean dense;
    private final int rate;
    int moved, crossed, reused, tested, returned;
    long fingerprint, moveNs, queryNs;

    Fixture(ServerLevel world, int n, int q, boolean dense, int rate, boolean enabled) {
        this.world = world;
        this.dense = dense;
        this.rate = rate;
        actors = new ArmorStand[n];
        boxes = new AABB[q];
        index = enabled ? new Sensors<>() : null;
        String backend = System.getProperty("chronon.batch");
        batch = enabled && backend != null
            ? new BatchBridge(q, Math.multiplyExact(2, n), BatchBridge.Backend.valueOf(backend))
            : null;
        for (int i = 0; i < n; i++) {
            ArmorStand a = new ArmorStand(world, coord(rng), 10, coord(rng));
            a.setUUID(new UUID(100, i + 1));
            a.setNoGravity(true);
            if (!world.addFreshEntity(a)) throw new AssertionError("spawn " + i);
            actors[i] = a;
        }
        Random sites = new Random(42);
        for (int i = 0; i < q; i++) {
            double x = coord(sites), z = coord(sites);
            boxes[i] = new AABB(x-1, 9, z-1, x+1, 13, z+1);
            if (enabled) slots.add(index.new Slot(x-1, z-1, x+1, z+1));
            if (batch != null) batch.sensor(x-1, z-1, x+1, z+1);
        }
    }

    private double coord(Random r) {
        return 32 + (r.nextDouble() - 0.5) * (dense ? 12 : 60);
    }

    private void invalidate(AABB b) {
        if (batch != null) batch.change(b.minX, b.minZ, b.maxX, b.maxZ);
        else if (index != null) index.changed(b.minX, b.minZ, b.maxX, b.maxZ);
    }

    void clear() {
        for (ArmorStand a : actors) a.discard();
    }

    void move(Entity a, double x, double z) {
        invalidate(a.getBoundingBox());
        if ((int)a.getX()/16 != (int)x/16 || (int)a.getZ()/16 != (int)z/16) crossed++;
        a.setPos(x, 10, z);
        invalidate(a.getBoundingBox());
        moved++;
    }

    @Override public boolean test(Entity e) {
        tested++;
        long id = e.getUUID().getLeastSignificantBits();
        fingerprint = 31 * fingerprint + id;
        return ((id + step) & 1) == 0;
    }

    private int step;

    List<Entity> query(int i, Predicate<Entity> p) {
        AABB b = boxes[i];
        if (index == null) return world.getEntities((Entity)null, b, p);
        var slot = slots.get(i);
        List<Entity> prior = slot.read();
        if (prior == null) {
            List<Entity> record = slot.begin();
            List<Entity> result = world.getEntities((Entity)null, b, e -> {
                record.add(e);
                return p.test(e);
            });
            slot.commit();
            return result;
        }
        reused++;
        List<Entity> result = new ArrayList<>();
        for (Entity e : prior)
            if (e.getBoundingBox().intersects(b) && p.test(e)) result.add(e);
        return result;
    }

    void run(int t) {
        step = t;
        moved = crossed = reused = tested = returned = 0;
        fingerprint = 1;
        long start = System.nanoTime();
        for (ArmorStand a : actors) {
            if (rng.nextInt(1000) < rate) move(a, coord(rng), coord(rng));
        }
        // The lab has a complete write phase, then reads all fixed sensors.
        // Flush before any query and use the original host path for every miss.
        if (batch != null) {
            batch.flush();
            for (int i = 0; i < boxes.length; i++)
                if (batch.dirty(i)) slots.get(i).invalidate();
        }
        long mid = System.nanoTime();
        for (int i = 0; i < boxes.length; i++) {
            fingerprint = 31 * fingerprint - i;
            List<Entity> result = query(i, this);
            returned += result.size();
            fingerprint = 31 * fingerprint - result.size();
            for (Entity e : result) fingerprint = 31 * fingerprint + e.getUUID().getLeastSignificantBits();
        }
        moveNs = mid - start;
        queryNs = System.nanoTime() - mid;
    }

    void checkTicking(int ticks) {
        for (ArmorStand a : actors)
            if (a.tickCount != ticks || a.isRemoved())
                throw new AssertionError("expected " + ticks + " ticks, got " + a.tickCount);
    }
}
