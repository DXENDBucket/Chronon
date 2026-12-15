package chronon.mixin;

import chronon.Lab;
import net.minecraft.world.level.entity.EntitySection;
import net.minecraft.world.phys.AABB;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(EntitySection.class)
abstract class Section {
    @Redirect(method = "getEntities(Lnet/minecraft/world/phys/AABB;Lnet/minecraft/util/AbortableIterationConsumer;)Lnet/minecraft/util/AbortableIterationConsumer$Continuation;",
              at = @At(value = "INVOKE", target = "Lnet/minecraft/world/phys/AABB;intersects(Lnet/minecraft/world/phys/AABB;)Z"))
    private boolean count(AABB entity, AABB sensor) {
        Lab.candidates++;
        boolean hit = entity.intersects(sensor);
        if (hit) Lab.intersections++;
        return hit;
    }
    @Inject(method = "add", at = @At("HEAD"))
    private void added(CallbackInfo ci) { Lab.adds++; }
}
