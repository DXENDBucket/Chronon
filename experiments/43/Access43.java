package research.deadlines.mixin;

import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.file.Path;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.chunk.storage.*;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.gen.*;

@Mixin(RegionFile.class)
public interface Access43 {
    @Accessor("header") ByteBuffer header43();
    @Accessor("version") RegionFileVersion version43();
    @Accessor("info") RegionStorageInfo info43();
    @Invoker("getExternalChunkPath") Path external43(ChunkPos pos);
    @Invoker("writeHeader") void writeHeader43() throws IOException;
}
