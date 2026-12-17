package research.line;

import net.minecraft.core.*;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.*;
import net.minecraft.world.level.block.entity.*;

/** Piggybacks on the machine epoch, for regular loaded layouts only. */
public final class Flow83 {
    private static Object token;
    private static Level world;
    public static int pulled,pushed;
    private Flow83() {}

    public static void reset() { pulled=pushed=0; }
    public static void clear() { world=null; token=null; }

    public static boolean approve(Level w,BlockPos[] pos,int n) {
        clear();
        if (!Epoch67.live() || n<=0 || n>pos.length) return false;
        Object next=new Object();
        var side=Direction.values();
        for (int i=0;i<n;i++) {
            var p=pos[i];
            var m=w.getBlockEntity(p);
            if (!(m instanceof example.line.StonePress.Machine) || !Epoch67.allowed(m)) return false;
            var h=p.above();
            var b=h.above();
            var pipe=w.getBlockEntity(h);
            var raw=w.getBlockEntity(b);
            if (pipe==null || pipe.getClass()!=HopperBlockEntity.class || pipe.isRemoved()
                    || raw==null || raw.getClass()!=BarrelBlockEntity.class || raw.isRemoved()
                    || !w.getBlockState(h).is(Blocks.HOPPER) || !w.getBlockState(b).is(Blocks.BARREL)
                    || w.getBlockState(h).getValue(HopperBlock.FACING)!=Direction.DOWN
                    || !w.getBlockState(b.above()).is(Blocks.AIR)) return false;
            for (var d:side) if (d.getAxis().isHorizontal()) {
                var q=h.relative(d);
                if (!w.hasChunkAt(q) || !w.getBlockState(q).is(Blocks.AIR)
                        || !w.getBlockState(q.above()).is(Blocks.AIR)) return false;
            }
            // Directly adjacent vertical conductors could forward a weak change check.
            if (w.getBlockState(p.below()).getWeakChanges(w,p.below())
                    || w.getBlockState(p).getWeakChanges(w,p)
                    || w.getBlockState(b.above()).getWeakChanges(w,b.above())) return false;
            ((Pass67)pipe).chronon$grant(next);
            ((Pass67)raw).chronon$grant(next);
        }
        token=next;
        world=w;
        return true;
    }

    public static boolean commit(BlockEntity b) {
        if (token==null || !Epoch67.live() || world!=b.getLevel() || b.isRemoved()
                || ((Pass67)b).chronon$epoch()!=token) return false;
        world.blockEntityChanged(b.getBlockPos());
        if (b instanceof HopperBlockEntity) pushed++;
        else pulled++;
        return true;
    }
}
