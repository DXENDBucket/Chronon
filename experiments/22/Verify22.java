package research.deadlines.mixin;

import java.util.function.BooleanSupplier;
import net.minecraft.server.MinecraftServer;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.*;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import research.deadlines.Overwrite;

@Mixin(MinecraftServer.class)
abstract class Verify22 {
    @Inject(method="tickServer",at=@At("HEAD"))
    private void verify22(BooleanSupplier budget,CallbackInfo ci) throws Exception {
        Overwrite.run();
        ((MinecraftServer)(Object)this).halt(false);
    }
}
