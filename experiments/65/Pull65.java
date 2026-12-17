package research.guard;

import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.entity.*;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.*;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;
import research.line.Fast65;

@Mixin(HopperBlockEntity.class)
abstract class Pull65 {
    @Inject(method="suckInItems",at=@At("HEAD"),cancellable=true)
    private static void check65(Level w,Hopper hopper,CallbackInfoReturnable<Boolean> ci) {
        if (Fast65.empty(w,hopper)) ci.setReturnValue(false);
    }
}
