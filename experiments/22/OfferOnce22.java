package research.deadlines.mixin;

import com.mojang.datafixers.util.Either;
import java.util.concurrent.CompletableFuture;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.chunk.storage.*;
import org.spongepowered.asm.mixin.*;
import org.spongepowered.asm.mixin.injection.*;
import org.spongepowered.asm.mixin.injection.callback.*;
import research.deadlines.Overwrite;

/** Alternative to Offer22, measured only in the separate overwrite test. */
@Mixin(IOWorker.class)
abstract class OfferOnce22 {
    @Shadow @Final private RegionFileStorage storage;

    @Inject(method="lambda$store$3",at=@At("RETURN"))
    private void offerOnce22(ChunkPos pos,CompoundTag tag,
            CallbackInfoReturnable<Either<CompletableFuture<Void>,Exception>> ci) {
        var result=ci.getReturnValue().left().orElse(null);
        if (result!=null) Overwrite.first(storage,pos,tag,result);
    }
}
