package research.deadlines.mixin;

import java.util.function.BooleanSupplier;
import net.minecraft.server.MinecraftServer;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.*;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import research.deadlines.Barrels;

@Mixin(MinecraftServer.class)
abstract class Prepare {
    @Inject(method="tickServer", at=@At("HEAD"))
    private void prepare19(BooleanSupplier budget, CallbackInfo ci) {
        var server=(MinecraftServer)(Object)this;
        Barrels.load(server.overworld(),true);
        Barrels.verify(server.overworld(),0);
        System.out.println("PREPARED_19");
        server.halt(false);
    }
}
