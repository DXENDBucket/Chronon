package research.deadlines.mixin;

import com.mojang.datafixers.util.Either;
import it.unimi.dsi.fastutil.longs.Long2LongMap;
import java.nio.ByteBuffer;
import java.util.concurrent.CompletableFuture;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.server.level.*;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.chunk.storage.*;
import org.spongepowered.asm.mixin.*;
import org.spongepowered.asm.mixin.injection.*;
import org.spongepowered.asm.mixin.injection.callback.*;
import research.deadlines.Save15;

@Mixin(ChunkMap.class)
abstract class Check40 {
    @Shadow @Final private Long2LongMap chunkSaveCooldowns;

    // A sample just before the host checks its clock, after holder and chunk checks.
    @Inject(method="saveChunkIfNeeded",at=@At(value="INVOKE",target="Ljava/lang/System;currentTimeMillis()J"))
    private void gate40(ChunkHolder holder,CallbackInfoReturnable<Boolean> ci) {
        Save15.gate((ChunkMap)(Object)this,holder.getPos(),chunkSaveCooldowns);
    }
}

@Mixin(ChunkStorage.class)
abstract class Request40 {
    @Inject(method="write",at=@At("HEAD"))
    private void submit40(ChunkPos pos,CompoundTag tag,CallbackInfoReturnable<CompletableFuture<Void>> ci) {
        Save15.schedule(pos,tag);
    }
    @Inject(method="write",at=@At("RETURN"))
    private void sent40(ChunkPos pos,CompoundTag tag,CallbackInfoReturnable<CompletableFuture<Void>> ci) {
        Save15.sent(tag,ci.getReturnValue());
    }
}

@Mixin(IOWorker.class)
abstract class Pending40 {
    @Inject(method="lambda$store$3",at=@At("RETURN"))
    private void pending40(ChunkPos pos,CompoundTag tag,
            CallbackInfoReturnable<Either<CompletableFuture<Void>,Exception>> ci) {
        Save15.pending(tag,ci.getReturnValue().left().orElse(null));
    }
}

@Mixin(RegionFileStorage.class)
abstract class Encode40 {
    @Inject(method="write",at=@At("HEAD"))
    private void enter40(ChunkPos pos,CompoundTag tag,CallbackInfo ci) { Save15.storage(tag,true); }
    @Inject(method="write",at=@At("RETURN"))
    private void leave40(ChunkPos pos,CompoundTag tag,CallbackInfo ci) { Save15.storage(tag,false); }
}

@Mixin(RegionFile.class)
abstract class Disk40 {
    @Inject(method="write",at=@At("HEAD"))
    private void begin40(ChunkPos pos,ByteBuffer buf,CallbackInfo ci) { Save15.file(pos,buf,true); }
    @Inject(method="write",at=@At("RETURN"))
    private void end40(ChunkPos pos,ByteBuffer buf,CallbackInfo ci) { Save15.file(pos,buf,false); }
}
