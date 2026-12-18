package research.guard;

import net.minecraft.server.MinecraftServer;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.*;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;
import research.line.Barrier159;

@Mixin(MinecraftServer.class)
abstract class Saves159 {
    @Inject(method="saveEverything",at=@At("HEAD"),require=1)
    private void start159(CallbackInfoReturnable<Boolean> ci) { Barrier159.before(); }
    @Inject(method="saveEverything",at=@At("RETURN"),require=1)
    private void end159(CallbackInfoReturnable<Boolean> ci) { Barrier159.after(); }
}
