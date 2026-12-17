package research.guard;

import java.util.concurrent.CompletableFuture;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.server.level.*;
import net.minecraft.world.level.chunk.ChunkAccess;
import net.minecraft.world.level.chunk.storage.ChunkSerializer;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.*;
import research.line.Writes107;

@Mixin(ChunkMap.class)
abstract class Chunks107 {
    @Redirect(method="save(Lnet/minecraft/world/level/chunk/ChunkAccess;)Z",at=@At(value="INVOKE",
        target="Lnet/minecraft/world/level/chunk/storage/ChunkSerializer;write(Lnet/minecraft/server/level/ServerLevel;Lnet/minecraft/world/level/chunk/ChunkAccess;)Lnet/minecraft/nbt/CompoundTag;"),
        require=1,allow=1)
    private CompoundTag encode107(ServerLevel level,ChunkAccess chunk) {
        long a=System.nanoTime();
        var value=ChunkSerializer.write(level,chunk);
        Writes107.encoded(level,chunk,a,System.nanoTime());
        return value;
    }

    @Redirect(method="save(Lnet/minecraft/world/level/chunk/ChunkAccess;)Z",at=@At(value="INVOKE",
        target="Lnet/minecraft/server/level/ChunkMap;write(Lnet/minecraft/world/level/ChunkPos;Lnet/minecraft/nbt/CompoundTag;)Ljava/util/concurrent/CompletableFuture;"),
        require=1,allow=1)
    private CompletableFuture<Void> store107(ChunkMap map,ChunkPos pos,CompoundTag data) {
        var f=map.write(pos,data);
        Writes107.observe(f);
        return f;
    }
}
