package example;

import dev.chronon.neoforge.EntitySensors;
import java.util.List;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.phys.AABB;

/** A mod can keep this on its machine. Rebuild when the shape or slot order changes. */
public final class DetectorArray {
    private final EntitySensors sensors;

    public DetectorArray(List<AABB> zones) {
        sensors = EntitySensors.of(zones);
    }

    public List<List<Entity>> sample(ServerLevel level, Entity owner) {
        return sensors.scanReadOnly(level, owner, (slot, entity) -> entity.isAlive()).hits();
    }
}
