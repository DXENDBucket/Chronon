package research.deadlines.mixin;

import java.io.*;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.util.zip.DeflaterOutputStream;
import net.minecraft.world.level.chunk.storage.*;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.*;
import research.deadlines.Probe35;

@Mixin(RegionFileVersion.class)
abstract class Deflate35 {
    @Redirect(method="lambda$static$3",at=@At(value="NEW",target="java/util/zip/DeflaterOutputStream"))
    private static DeflaterOutputStream deflate35(OutputStream out) {
        return Probe35.create(out);
    }
}

@Mixin(RegionFile.class)
abstract class Writes35 {
    @Redirect(method={"write","writeHeader"},at=@At(value="INVOKE",
            target="Ljava/nio/channels/FileChannel;write(Ljava/nio/ByteBuffer;J)I"))
    private int write35(FileChannel file,ByteBuffer data,long offset) throws IOException {
        return Probe35.write(file,data,offset);
    }
}
