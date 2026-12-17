package research.guard;

import net.minecraft.world.level.block.entity.HopperBlockEntity;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.*;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import research.line.Observer83;

/** Behavior test only. Change the neighborhood after extraction but before the static mark. */
@Mixin(HopperBlockEntity.class)
abstract class Trip86 {
    @Inject(method="setCooldown",at=@At("HEAD"),require=1)
    private void trip86(int cooldown,CallbackInfo ci) {
        if (cooldown==8) Observer83.trip((HopperBlockEntity)(Object)this);
    }
}
