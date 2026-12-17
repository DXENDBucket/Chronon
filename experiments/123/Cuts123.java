package research.guard;

import net.minecraft.server.level.*;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.world.level.chunk.ChunkAccess;
import net.minecraft.world.level.chunk.storage.ChunkSerializer;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.*;
import research.line.Trace123;

@Mixin(ChunkMap.class)
abstract class Cuts123 {
    @Redirect(method="save(Lnet/minecraft/world/level/chunk/ChunkAccess;)Z", at=@At(value="INVOKE",
        target="Lnet/minecraft/world/level/chunk/storage/ChunkSerializer;write(Lnet/minecraft/server/level/ServerLevel;Lnet/minecraft/world/level/chunk/ChunkAccess;)Lnet/minecraft/nbt/CompoundTag;"),
        require=1, allow=1)
    private CompoundTag cut(ServerLevel level, ChunkAccess chunk) {
        var p=chunk.getPos();
        if (!Trace123.target(level,p.x,p.z)) return ChunkSerializer.write(level,chunk);
        Trace123.start();
        var value=ChunkSerializer.write(level,chunk);
        Trace123.end(p.x,p.z,value);
        return value;
    }
}
