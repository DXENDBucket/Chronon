package research.deadlines.mixin;

import java.util.function.BooleanSupplier;
import net.minecraft.server.MinecraftServer;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.*;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import research.deadlines.Bench21;

@Mixin(MinecraftServer.class)
abstract class Replay21 {
    @Inject(method="tickServer", at=@At("HEAD"))
    private void replay21(BooleanSupplier budget, CallbackInfo ci) throws Exception {
        var server=(MinecraftServer)(Object)this;
        Bench21.run(server);
        server.halt(false);
    }
}
