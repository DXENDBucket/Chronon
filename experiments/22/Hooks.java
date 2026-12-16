package research.deadlines.mixin;

import com.mojang.datafixers.util.Either;
import java.io.*;
import java.util.concurrent.CompletableFuture;
import net.minecraft.nbt.*;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.chunk.storage.*;
import org.spongepowered.asm.mixin.*;
import org.spongepowered.asm.mixin.injection.*;
import org.spongepowered.asm.mixin.injection.callback.*;
import research.deadlines.Prep;

@Mixin(IOWorker.class)
abstract class Offer22 {
    @Shadow @Final private RegionFileStorage storage;

    @Inject(method="lambda$store$3",at=@At("RETURN"))
    private void offer22(ChunkPos pos,CompoundTag tag,
            CallbackInfoReturnable<Either<CompletableFuture<Void>,Exception>> ci) {
        var result=ci.getReturnValue().left().orElse(null);
        if (result!=null) Prep.offer(storage,pos,tag,result);
    }
}

@Mixin(RegionFileStorage.class)
abstract class Use22 {
    @Redirect(method="write",at=@At(value="INVOKE",
        target="Lnet/minecraft/world/level/chunk/storage/RegionFile;getChunkDataOutputStream(Lnet/minecraft/world/level/ChunkPos;)Ljava/io/DataOutputStream;"))
    private DataOutputStream stream22(RegionFile file,ChunkPos pos,ChunkPos original,CompoundTag tag) throws IOException {
        return Prep.stream((RegionFileStorage)(Object)this,file,pos,tag);
    }

    @Redirect(method="write",at=@At(value="INVOKE",
        target="Lnet/minecraft/nbt/NbtIo;write(Lnet/minecraft/nbt/CompoundTag;Ljava/io/DataOutput;)V"))
    private void write22(CompoundTag tag,DataOutput output) throws IOException {
        if (!(output instanceof Prep.Prepared)) NbtIo.write(tag,output);
    }
}
