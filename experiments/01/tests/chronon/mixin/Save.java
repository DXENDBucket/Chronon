package chronon.mixin;

import net.minecraft.server.MinecraftServer;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

@Mixin(MinecraftServer.class)
abstract class Save {
    @Unique private long chronon$start;

    @Inject(method="saveEverything",at=@At("HEAD"))
    private void start(boolean silent, boolean flush, boolean forced, CallbackInfoReturnable<Boolean> ci) {
        chronon$start = System.nanoTime();
    }

    @Inject(method="saveEverything",at=@At("RETURN"))
    private void end(boolean silent, boolean flush, boolean forced, CallbackInfoReturnable<Boolean> ci) {
        long elapsed = System.nanoTime() - chronon$start;
        System.out.println("Autosave probe tick=" + ((MinecraftServer)(Object)this).getTickCount()
            + " saveEverything_ns=" + elapsed + " returned=" + ci.getReturnValue());
    }
}
