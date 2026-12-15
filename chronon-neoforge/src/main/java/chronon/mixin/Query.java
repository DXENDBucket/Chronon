package chronon.mixin;

import chronon.Lab;
import java.util.List;
import java.util.function.Predicate;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.level.Level;
import net.minecraft.world.phys.AABB;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

@Mixin(Level.class)
abstract class Query {
    private static final String TARGET = "getEntities(Lnet/minecraft/world/entity/Entity;Lnet/minecraft/world/phys/AABB;Ljava/util/function/Predicate;)Ljava/util/List;";

    @Inject(method = TARGET, at = @At("HEAD"))
    private void enter(Entity except, AABB box, Predicate<? super Entity> filter,
                       CallbackInfoReturnable<List<Entity>> ci) {
        Lab.queryStart = System.nanoTime();
        Lab.calls++;
    }

    @Inject(method = TARGET, at = @At("RETURN"))
    private void exit(Entity except, AABB box, Predicate<? super Entity> filter,
                      CallbackInfoReturnable<List<Entity>> ci) {
        Lab.queryNs += System.nanoTime() - Lab.queryStart;
        Lab.hits += ci.getReturnValue().size();
    }
}
