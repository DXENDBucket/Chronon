package research.line;

import java.util.*;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.entity.*;
import static research.line.Bench49.*;

/** Only for this closed, fixed-order server. No players, no unload, rebind or world border edits. */
public final class Term95 {
    private static Level world;
    private static List<TickingBlockEntity> bound;
    private static int n;
    static int turns;

    static void attach(Level level,int count) {
        world=level;
        n=count;
        bound=null;
    }

    private static boolean approve(List<TickingBlockEntity> list) {
        for (int i=0;i<n;i++) {
            var m=machines[i];
            var h=hoppers[i];
            if (!matches(list.get(2*i),m) || !matches(list.get(2*i+1),h)) return false;
        }
        bound=list;
        return true;
    }

    private static boolean matches(TickingBlockEntity t,BlockEntity b) {
        var p=t.getPos();
        return !t.isRemoved() && p.equals(b.getBlockPos()) && !b.isRemoved() &&
                world.getBlockEntity(p)==b && world.getWorldBorder().isWithinBounds(p)
                && b.getType().isValid(world.getBlockState(p)) && world.shouldTickBlocksAt(p);
    }

    public static Iterator<TickingBlockEntity> dispatch(Level level,List<TickingBlockEntity> list) {
        if (level!=world || !active || !Epoch67.live() || !level.tickRateManager().runsNormally()
                || list.size()!=2*n || (list!=bound && !approve(list))) return list.iterator();
        // Probe one representative position per permanently forced chunk.
        for (int z=0;z<32;z+=8) for (int x=0;x<32;x+=8)
            if (!level.shouldTickBlocksAt(pos[32*z+x])) return list.iterator();
        for (int i=0;i<n;i++) {
            var m=machines[i];
            var h=hoppers[i];
            if (m.isRemoved()) return list.listIterator(2*i);
            ((Turn95)(Object)m).chronon$advance(level,m.getBlockPos());
            turns++;
            if (!Epoch67.live() || h.isRemoved()) return list.listIterator(2*i+1);
            HopperBlockEntity.pushItemsTick(level,h.getBlockPos(),h.getBlockState(),h);
            turns++;
            if (!Epoch67.live()) return list.listIterator(2*i+2);
        }
        return Collections.emptyIterator();
    }
}
