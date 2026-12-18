package research.guard;

import java.io.*;
import java.util.zip.DeflaterOutputStream;
import net.minecraft.nbt.*;
import net.minecraft.world.level.chunk.storage.*;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.*;
import research.line.Trace174;

@Mixin(RegionFileVersion.class)
abstract class Zip176 {
    @Redirect(method="lambda$static$3",at=@At(value="NEW",target="java/util/zip/DeflaterOutputStream"),require=1,allow=1)
    private static DeflaterOutputStream zip176(OutputStream out) {
        return Trace174.compressor(out);
    }
}

@Mixin(RegionFileStorage.class)
abstract class Cost176 {
    @Redirect(method="write",at=@At(value="INVOKE",
            target="Lnet/minecraft/nbt/NbtIo;write(Lnet/minecraft/nbt/CompoundTag;Ljava/io/DataOutput;)V"),
            require=1,allow=1)
    private void tag176(CompoundTag tag,DataOutput out) throws IOException {
        Trace174.nbt(tag,out);
    }
}
