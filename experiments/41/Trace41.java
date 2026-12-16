package research.deadlines.mixin;

import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.util.concurrent.CompletableFuture;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.chunk.storage.*;
import net.minecraft.world.level.entity.ChunkEntities;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.*;
import org.spongepowered.asm.mixin.injection.callback.*;
import research.deadlines.Save15;

@Mixin(EntityStorage.class)
abstract class Entities41 {
    @Inject(method="storeEntities",at=@At("HEAD"))
    private void start41(ChunkEntities<Entity> group,CallbackInfo ci) {
        Save15.start(this,group.getPos(),group.isEmpty());
    }
    @Inject(method="storeEntities",at=@At("RETURN"))
    private void stop41(ChunkEntities<Entity> group,CallbackInfo ci) { Save15.stop(); }

    @Inject(method="flush",at=@At("HEAD"))
    private void wait41(boolean sync,CallbackInfo ci) { Save15.waitFor(this,sync,true); }
    @Inject(method="flush",at=@At("RETURN"))
    private void waited41(boolean sync,CallbackInfo ci) { Save15.waitFor(this,sync,false); }
}

@Mixin(SimpleRegionStorage.class)
abstract class Submit41 {
    @Inject(method="write",at=@At("HEAD"))
    private void submit41(ChunkPos pos,CompoundTag tag,CallbackInfoReturnable<CompletableFuture<Void>> ci) {
        Save15.submit(pos,tag);
    }
    @Inject(method="write",at=@At("RETURN"))
    private void sent41(ChunkPos pos,CompoundTag tag,CallbackInfoReturnable<CompletableFuture<Void>> ci) {
        Save15.sent(ci.getReturnValue());
    }
}

@Mixin(RegionFileStorage.class)
abstract class Encode41 {
    @Inject(method="write",at=@At("HEAD"))
    private void enter41(ChunkPos pos,CompoundTag tag,CallbackInfo ci) { Save15.storage(tag,true); }
    @Inject(method="write",at=@At("RETURN"))
    private void leave41(ChunkPos pos,CompoundTag tag,CallbackInfo ci) { Save15.storage(tag,false); }
}

@Mixin(RegionFile.class)
abstract class Files41 {
    @Redirect(method={"write","writeHeader"},at=@At(value="INVOKE",
            target="Ljava/nio/channels/FileChannel;write(Ljava/nio/ByteBuffer;J)I"))
    private int write41(FileChannel file,ByteBuffer data,long offset) throws IOException {
        return Save15.write((RegionFile)(Object)this,file,data,offset);
    }
    @Inject(method="flush",at=@At("HEAD"))
    private void force41(CallbackInfo ci) { Save15.force((RegionFile)(Object)this,true); }
    @Inject(method="flush",at=@At("RETURN"))
    private void forced41(CallbackInfo ci) { Save15.force((RegionFile)(Object)this,false); }
}
