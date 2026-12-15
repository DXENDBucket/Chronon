package dev.chronon.neoforge;

import dev.chronon.api.SpatialPlan;
import dev.chronon.api.SpatialPlan.Box;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.phys.AABB;

/**
 * Compile once per set of fixed regions. Scan on the server thread at a read-only
 * boundary. No entity, level, or previous result is retained by this object.
 * Use direct() when writes, query interception, or reentrant filters are possible.
 */
public final class EntitySensors {
    @FunctionalInterface
    public interface Filter {
        boolean test(int slot, Entity entity);
    }

    public enum Route { BATCH, DIRECT, DISABLED, GEOMETRY, MULTIPART, UNSUPPORTED_ENTITY }
    public record Result(List<List<Entity>> hits, Route route) {}

    private final List<AABB> boxes;
    private final SpatialPlan plan;
    private final AABB envelope;

    public static EntitySensors of(List<AABB> boxes) {
        return new EntitySensors(List.copyOf(boxes));
    }

    private EntitySensors(List<AABB> boxes) {
        this.boxes = boxes;
        plan = boxes.size()<2 ? null : SpatialPlan.compile(boxes.stream().map(EntitySensors::box).toList()).orElse(null);
        if (plan == null) {
            envelope = null;
        } else {
            Box b = plan.bounds();
            envelope = new AABB(b.minX(),b.minY(),b.minZ(),b.maxX(),b.maxY(),b.maxZ());
        }
    }

    private static Box box(AABB b) {
        return new Box(b.minX,b.minY,b.minZ,b.maxX,b.maxY,b.maxZ);
    }

    private static void check(ServerLevel level, Filter filter) {
        Objects.requireNonNull(filter);
        if (!level.getServer().isSameThread()) throw new IllegalStateException("server thread required");
    }

    public Result scanReadOnly(ServerLevel level, Filter filter) {
        return scanReadOnly(level, null, filter);
    }

    /**
     * One union query, followed by exact per-slot filtering in host order.
     * The filter must not modify the world. Never delay a write across this call.
     */
    public Result scanReadOnly(ServerLevel level, Entity except, Filter filter) {
        check(level,filter);
        if (Boolean.getBoolean("chronon.disableBatch")) return original(level,except,filter,Route.DISABLED);
        if (plan==null) return original(level,except,filter,Route.GEOMETRY);
        if (!level.getPartEntities().isEmpty()) return original(level,except,filter,Route.MULTIPART);

        List<Entity> candidates = level.getEntities(except,envelope,e -> true);
        List<List<Entity>> rows = new ArrayList<>(boxes.size());
        for (int slot=0; slot<boxes.size(); slot++) rows.add(new ArrayList<>());
        for (Entity e : candidates) {
            AABB b=e.getBoundingBox();
            // A child query scans only sections near its box. Conservatively
            // restrict fast-path boxes to the host's horizontal and Y padding.
            if (!(b.minX>=e.getX()-2 && b.maxX<=e.getX()+2 &&
                  b.minZ>=e.getZ()-2 && b.maxZ<=e.getZ()+2 &&
                  b.minY>=e.getY() && b.maxY<=e.getY()+4))
                return original(level,except,filter,Route.UNSUPPORTED_ENTITY);
            plan.forEachMatch(box(b), slot -> rows.get(slot).add(e));
        }
        // Never call user code before the fallback decision. Never retry a filter.
        for (int i=0;i<rows.size();i++) {
            List<Entity> row=rows.get(i);
            int kept=0;
            for (int j=0;j<row.size();j++) {
                Entity e=row.get(j);
                if (filter.test(i,e)) row.set(kept++,e);
            }
            while (row.size()>kept) row.remove(row.size()-1);
        }
        return new Result(rows,Route.BATCH);
    }

    /** Explicit opt-out. Runs one ordinary getEntities call per input slot. */
    public Result direct(ServerLevel level, Entity except, Filter filter) {
        check(level,filter);
        return original(level,except,filter,Route.DIRECT);
    }

    private Result original(ServerLevel level, Entity except, Filter filter, Route route) {
        List<List<Entity>> rows = new ArrayList<>(boxes.size());
        for (int i=0;i<boxes.size();i++) {
            int slot=i;
            rows.add(level.getEntities(except,boxes.get(i),e -> filter.test(slot,e)));
        }
        return new Result(rows,route);
    }
}
