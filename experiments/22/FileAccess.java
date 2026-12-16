package research.deadlines.mixin;

import java.io.IOException;
import java.nio.ByteBuffer;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.chunk.storage.*;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.gen.*;

@Mixin(RegionFile.class)
public interface FileAccess {
    @Accessor("version") RegionFileVersion chrononVersion();
    @Invoker("write") void chrononWrite(ChunkPos pos,ByteBuffer data) throws IOException;
}
