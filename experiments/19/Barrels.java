package research.deadlines;

import java.util.*;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.*;
import net.minecraft.world.Container;
import net.minecraft.world.item.*;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.block.Blocks;

public final class Barrels {
    static final int BATCH=32, ROWS=16, N=BATCH*ROWS;
    static final TicketType<ChunkPos> KEEP=TicketType.create("chronon19",Comparator.comparingLong((ChunkPos p)->p.toLong()));

    static ChunkPos position(int i) { return new ChunkPos(192+i%BATCH,200+i/BATCH); }

    public static void load(ServerLevel level,boolean create) {
        if (level.getSeed()!=1002026L) throw new AssertionError("seed");
        var source=level.getChunkSource();
        for (int i=0;i<N;i++) {
            var p=position(i);
            source.addRegionTicket(KEEP,p,0,p);
            var chunk=level.getChunk(p.x,p.z);
            if (create && (!level.getBlockState(block(i)).is(Blocks.BEDROCK) ||
                    !level.setBlock(block(i),Blocks.BARREL.defaultBlockState(),3)))
                throw new AssertionError(p);
        }
        if (create) for (int i=0;i<N;i++) change(level,i,0);
    }

    static BlockPos block(int i) {
        var p=position(i);
        return new BlockPos(16*p.x+6,-64,16*p.z+6);
    }

    static Container barrel(ServerLevel level,int i) {
        var p=block(i);
        if (!level.getBlockState(p).is(Blocks.BARREL)) throw new AssertionError("missing "+p);
        return (Container)Objects.requireNonNull(level.getBlockEntity(p));
    }

    static void change(ServerLevel level,int i,int step) {
        barrel(level,i).setItem(i%27,new ItemStack(Items.COPPER_INGOT,1+i%BATCH+step));
    }

    public static void verify(ServerLevel level,int step) {
        for (int i=0;i<N;i++) {
            Container c=barrel(level,i);
            for (int j=0;j<27;j++) {
                var stack=c.getItem(j);
                if (j==i%27 ? !stack.is(Items.COPPER_INGOT) || stack.getCount()!=1+i%BATCH+step : !stack.isEmpty())
                    throw new AssertionError("inventory "+i+" slot "+j);
            }
        }
    }
}
