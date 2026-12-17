package research.guard;

import net.minecraft.world.level.block.entity.HopperBlockEntity;
import org.spongepowered.asm.mixin.*;
import research.line.Pipe100;

@Mixin(HopperBlockEntity.class)
abstract class Clock100 implements Pipe100 {
    @Shadow private long tickedGameTime;
    @Shadow private int cooldownTime;

    public boolean chronon$ready() { return cooldownTime==1; }
    public void chronon$step(long time,int cooldown) {
        tickedGameTime=time;
        cooldownTime=cooldown;
    }
}
