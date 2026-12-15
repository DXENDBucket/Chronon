package chronon.mixin;

import chronon.Lab;
import java.util.function.BooleanSupplier;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.TickTask;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(MinecraftServer.class)
abstract class Tick {
    @Inject(method = "tickServer", at = @At("HEAD"))
    private void start(BooleanSupplier budget, CallbackInfo ci) {
        Lab.start((MinecraftServer)(Object)this);
    }

    @Inject(method = "tickServer", at = @At("RETURN"))
    private void finish(BooleanSupplier budget, CallbackInfo ci) {
        Lab.finish((MinecraftServer)(Object)this);
    }

    @Inject(method = "doRunTask(Lnet/minecraft/server/TickTask;)V", at = @At("RETURN"))
    private void complete(TickTask task, CallbackInfo ci) { Lab.completed++; }
}
