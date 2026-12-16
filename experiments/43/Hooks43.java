package research.deadlines.mixin;

import java.io.*;
import java.nio.channels.FileChannel;
import net.minecraft.nbt.*;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.chunk.storage.*;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.*;
import org.spongepowered.asm.mixin.injection.callback.*;
import research.deadlines.Cache43;

@Mixin(RegionFileStorage.class)
abstract class Route43 {
    @Redirect(method="write",at=@At(value="INVOKE",
        target="Lnet/minecraft/world/level/chunk/storage/RegionFile;getChunkDataOutputStream(Lnet/minecraft/world/level/ChunkPos;)Ljava/io/DataOutputStream;"))
    private DataOutputStream stream43(RegionFile f,ChunkPos p,ChunkPos original,CompoundTag tag) throws IOException {
        return Cache43.stream(f,p,tag);
    }
    @Redirect(method="write",at=@At(value="INVOKE",
        target="Lnet/minecraft/nbt/NbtIo;write(Lnet/minecraft/nbt/CompoundTag;Ljava/io/DataOutput;)V"))
    private void encode43(CompoundTag tag,DataOutput out) throws IOException { Cache43.encode(tag,out); }
}

@Mixin(RegionFile.class)
abstract class Invalidate43 {
    @Inject(method="clear",at=@At("HEAD"))
    private void clear43(ChunkPos pos,CallbackInfo ci) { Cache43.forget((RegionFile)(Object)this,pos); }
    @Inject(method="write",at=@At("HEAD"))
    private void change43(ChunkPos pos,java.nio.ByteBuffer buf,CallbackInfo ci) {
        Cache43.forget((RegionFile)(Object)this,pos);
    }
    @Inject(method="close",at=@At("HEAD"))
    private void close43(CallbackInfo ci) { Cache43.forget((RegionFile)(Object)this,null); }
    @Redirect(method="flush",at=@At(value="INVOKE",target="Ljava/nio/channels/FileChannel;force(Z)V"))
    private void force43(FileChannel channel,boolean sync) throws IOException {
        try { channel.force(sync); }
        catch (IOException | RuntimeException failure) {
            Cache43.poison((RegionFile)(Object)this);
            throw failure;
        }
    }
}
