package research.deadlines.mixin;

import java.util.function.BooleanSupplier;
import net.minecraft.server.MinecraftServer;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import research.deadlines.Server13;

@Mixin(MinecraftServer.class)
abstract class Tick13 {
    @Inject(method="tickServer", at=@At("HEAD"))
    private void start13(BooleanSupplier budget, CallbackInfo ci) {
        Server13.start((MinecraftServer)(Object)this);
    }
    @Inject(method="tickServer", at=@At("RETURN"))
    private void finish13(BooleanSupplier budget, CallbackInfo ci) {
        Server13.finish((MinecraftServer)(Object)this);
    }
}
