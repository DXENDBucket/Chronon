package research.guard;

import java.util.Set;
import net.minecraft.core.BlockPos;
import net.minecraft.nbt.Tag;
import net.minecraft.world.level.chunk.ChunkAccess;
import net.minecraft.world.level.chunk.storage.ChunkSerializer;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.*;
import research.line.Packed157;

@Mixin(ChunkSerializer.class)
abstract class Section157 {
    private static final String POSITIONS="Lnet/minecraft/world/level/chunk/ChunkAccess;getBlockEntitiesPos()Ljava/util/Set;";

    @Redirect(method="write",at=@At(value="INVOKE",target=POSITIONS),require=1,allow=1)
    private static Set<BlockPos> capture(ChunkAccess chunk) {
        return Packed157.capture(chunk);
    }

    @ModifyArg(method="write",slice=@Slice(from=@At(value="INVOKE",target=POSITIONS)),
        at=@At(value="INVOKE",ordinal=0,
        target="Lnet/minecraft/nbt/CompoundTag;put(Ljava/lang/String;Lnet/minecraft/nbt/Tag;)Lnet/minecraft/nbt/Tag;"),
        index=1,require=1,allow=1)
    private static Tag attach(Tag list) {
        return Packed157.attach(list);
    }
}
