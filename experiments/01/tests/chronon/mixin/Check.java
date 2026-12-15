package chronon.mixin;

import chronon.Checks;
import java.util.function.BooleanSupplier;
import net.minecraft.server.MinecraftServer;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(MinecraftServer.class)
abstract class Check {
    @Inject(method="tickServer",at=@At("HEAD"))
    private void verify(BooleanSupplier budget, CallbackInfo ci) throws Exception {
        MinecraftServer server = (MinecraftServer)(Object)this;
        if (server.getTickCount()==60) {
            Checks.run(server.overworld());
            server.halt(false);
        }
    }
}
