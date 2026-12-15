package research.deadlines.mixin;

import java.nio.ByteBuffer;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.chunk.storage.RegionFile;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.*;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import research.deadlines.Save15;

@Mixin(RegionFile.class)
abstract class FileClock {
    @Inject(method="write", at=@At("HEAD"))
    private void begin20(ChunkPos pos, ByteBuffer buf, CallbackInfo ci) { Save15.file(pos,true); }

    @Inject(method="write", at=@At("RETURN"))
    private void end20(ChunkPos pos, ByteBuffer buf, CallbackInfo ci) { Save15.file(pos,false); }
}
