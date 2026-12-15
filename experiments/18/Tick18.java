package research.deadlines.mixin;

import java.io.IOException;
import java.util.function.BooleanSupplier;
import net.minecraft.server.MinecraftServer;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.*;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import research.deadlines.Save15;

@Mixin(MinecraftServer.class)
abstract class Tick18 {
    @Inject(method="tickServer", at=@At("HEAD"))
    private void begin18(BooleanSupplier budget, CallbackInfo ci) throws IOException {
        Save15.head((MinecraftServer)(Object)this);
    }

    @Inject(method="tickServer", at=@At("RETURN"))
    private void end18(BooleanSupplier budget, CallbackInfo ci) throws IOException {
        Save15.tail((MinecraftServer)(Object)this);
    }
}
