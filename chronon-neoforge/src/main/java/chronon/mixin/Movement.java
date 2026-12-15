package chronon.mixin;

import chronon.Lab;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(targets = "net.minecraft.world.level.entity.PersistentEntitySectionManager$Callback")
abstract class Movement {
    @Inject(method = "onMove", at = @At("HEAD"))
    private void start(CallbackInfo ci) {
        Lab.moveStart = System.nanoTime();
        Lab.callbacks++;
    }
    @Inject(method = "onMove", at = @At("RETURN"))
    private void finish(CallbackInfo ci) { Lab.moveNs += System.nanoTime() - Lab.moveStart; }
}
