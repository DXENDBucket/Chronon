package research.deadlines.mixin;

import java.io.*;
import java.util.function.BooleanSupplier;
import net.minecraft.server.MinecraftServer;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.*;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import research.deadlines.Terrain;

@Mixin(MinecraftServer.class)
abstract class Generate {
    @Inject(method="tickServer", at=@At("HEAD"))
    private void build17(BooleanSupplier budget, CallbackInfo ci) throws IOException {
        var server=(MinecraftServer)(Object)this;
        Terrain.load(server.overworld());
        System.out.println("TERRAIN_OK");
        server.halt(false);
    }
}
