package research.guard;

import java.nio.ByteBuffer;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.chunk.storage.*;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.*;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import research.line.Trace174;

// The storage and RegionFile cuts from 40, tied to the identity of the submitted NBT.
@Mixin(RegionFileStorage.class)
abstract class Storage174 {
    @Inject(method="write",at=@At("HEAD"),require=1)
    private void enter174(ChunkPos p,CompoundTag tag,CallbackInfo ci) { Trace174.enter(tag); }

    @Inject(method="write",at=@At("RETURN"),require=1)
    private void leave174(ChunkPos p,CompoundTag tag,CallbackInfo ci) { Trace174.leave(); }
}

@Mixin(RegionFile.class)
abstract class Region174 {
    @Inject(method="write",at=@At("HEAD"),require=1)
    private void before174(ChunkPos p,ByteBuffer buf,CallbackInfo ci) { Trace174.beginFile(buf); }

    @Inject(method="write",at=@At("RETURN"),require=1)
    private void after174(ChunkPos p,ByteBuffer buf,CallbackInfo ci) { Trace174.endFile(); }
}
