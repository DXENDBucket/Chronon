package research.guard;

import net.minecraft.server.level.ChunkMap;
import net.minecraft.world.level.chunk.ChunkAccess;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.*;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;
import research.line.Bench49;

@Mixin(ChunkMap.class)
abstract class Save50 {
    @Inject(method="save(Lnet/minecraft/world/level/chunk/ChunkAccess;)Z",at=@At("HEAD"))
    private void enter50(ChunkAccess chunk,CallbackInfoReturnable<Boolean> ci) {
        Bench49.startSave50(chunk.getPos().x,chunk.getPos().z);
    }

    @Inject(method="save(Lnet/minecraft/world/level/chunk/ChunkAccess;)Z",at=@At("RETURN"))
    private void leave50(ChunkAccess chunk,CallbackInfoReturnable<Boolean> ci) {
        Bench49.endSave50(ci.getReturnValue());
    }
}
