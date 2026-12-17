package research.guard;

import net.minecraft.world.level.block.entity.HopperBlockEntity;
import org.spongepowered.asm.mixin.*;
import research.line.Time96;

@Mixin(HopperBlockEntity.class)
abstract class Hopper96 implements Time96 {
    @Shadow private long tickedGameTime;
    @Shadow private int cooldownTime;
    public int chronon$cool() { return cooldownTime; }
    public long chronon$time() { return tickedGameTime; }
}
