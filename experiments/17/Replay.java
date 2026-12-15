package research.deadlines.mixin;

import java.io.*;
import java.util.function.BooleanSupplier;
import net.minecraft.server.MinecraftServer;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.*;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import research.deadlines.Bench;

@Mixin(MinecraftServer.class)
abstract class Replay {
    @Inject(method="tickServer", at=@At("HEAD"))
    private void replay17(BooleanSupplier budget, CallbackInfo ci) throws IOException {
        var server=(MinecraftServer)(Object)this;
        Bench.run(server.overworld());
        System.out.println("REPLAY_OK");
        server.halt(false);
    }
}
