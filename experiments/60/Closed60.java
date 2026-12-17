package research.line;

import example.line.StonePress;
import java.util.IdentityHashMap;
import net.minecraft.core.*;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.*;

/** Only valid during an isolated, fixed, server-thread-only plateau. No dynamic-world invalidation. */
public final class Closed60 {
    private static Level certified;
    private static final IdentityHashMap<StonePress.Machine,Boolean> members=new IdentityHashMap<>();

    public static void clear() { certified=null; members.clear(); }

    public static boolean approve(Level level,BlockPos[] positions,int n) {
        clear();
        if (n<=0 || n>positions.length) return false;
        Direction[] sides=Direction.values();
        for (int i=0;i<n;i++) {
            var p=positions[i];
            if (!level.getBlockState(p).is(StonePress.PRESS.get())) return false;
            if (!(level.getBlockEntity(p) instanceof StonePress.Machine machine)) return false;
            members.put(machine,Boolean.TRUE);
            for (var side:sides) {
                var q=p.relative(side);
                if (!level.hasChunkAt(q)) return false;
                var state=level.getBlockState(q);
                var block=state.getBlock();
                if (block!=Blocks.AIR && block!=Blocks.HOPPER && block!=Blocks.BARREL &&
                    block!=Blocks.REDSTONE_BLOCK) return false;
                if (state.isRedstoneConductor(level,q)) {
                    var far=q.relative(side);
                    if (!level.hasChunkAt(far)) return false;
                    var neighbor=level.getBlockState(far);
                    var other=neighbor.getBlock();
                    if (other!=Blocks.AIR && other!=StonePress.PRESS.get()) return false;
                    if (neighbor.getWeakChanges(level,far)) return false;
                }
            }
        }
        certified=level;
        return true;
    }

    public static boolean enabled(StonePress.Machine machine) {
        return certified!=null && certified==machine.getLevel() && members.containsKey(machine);
    }
    private Closed60() {}
}
