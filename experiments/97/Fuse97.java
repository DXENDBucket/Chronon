package research.line;

import net.minecraft.core.BlockPos;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.chunk.LevelChunk;

/** This fixture owns precisely [0,64) squared, with no unbind while the layout token is live. */
public final class Fuse97 {
    private static final LevelChunk[] chunks=new LevelChunk[16];
    private static Level world;
    static int calls,writes;

    static void bind(Level level) {
        world=level;
        for (int i=0;i<16;i++) chunks[i]=level.getChunk(i%4,i/4);
    }

    static void reset() { calls=writes=0; }

    static void mark(Level level,BlockPos pos) {
        int x=pos.getX()>>4,z=pos.getZ()>>4;
        if (level!=world || (x|z)<0 || (x|z)>3 || !Epoch67.live()) {
            level.blockEntityChanged(pos);
            return;
        }
        calls++;
        var chunk=chunks[x+4*z];
        // Do not assume dirty stays set even for the rest of this turn.
        if (!chunk.isUnsaved()) {
            chunk.setUnsaved(true);
            writes++;
        }
    }
}
