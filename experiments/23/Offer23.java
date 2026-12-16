package research.deadlines.mixin;

import com.mojang.datafixers.util.Either;
import java.util.concurrent.CompletableFuture;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.chunk.storage.*;
import org.spongepowered.asm.mixin.*;
import org.spongepowered.asm.mixin.injection.*;
import org.spongepowered.asm.mixin.injection.callback.*;
import research.deadlines.Prep;
import research.deadlines.Save15;

@Mixin(IOWorker.class)
abstract class Offer23 {
    @Shadow @Final private RegionFileStorage storage;

    @Inject(method="lambda$store$3",at=@At("HEAD"))
    private void start23(ChunkPos pos,CompoundTag tag,
            CallbackInfoReturnable<Either<CompletableFuture<Void>,Exception>> ci) {
        Save15.mailbox(tag,true);
    }

    @Inject(method="lambda$store$3",at=@At("RETURN"))
    private void finish23(ChunkPos pos,CompoundTag tag,
            CallbackInfoReturnable<Either<CompletableFuture<Void>,Exception>> ci) {
        var result=ci.getReturnValue().left().orElse(null);
        if (result!=null) Prep.offer(storage,pos,tag,result);
        Save15.mailbox(tag,false);
    }
}
