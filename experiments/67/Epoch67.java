package research.line;

import example.line.StonePress;
import net.minecraft.core.*;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.entity.*;

/** Single-threaded experiment. Only ordinary setBlock edits in a loaded, closed layout. */
public final class Epoch67 {
    private static Level world;
    private static Object epoch;
    private static boolean signal,finish;
    private static int floor;
    public static int power,silent,store;
    private Epoch67() {}

    public static void clear() { world=null; epoch=null; }
    public static boolean live() { return epoch!=null; }
    public static void invalidate(Level level,BlockPos p) {
        if (level==world && p.getY()>=floor) clear();
    }
    public static void select(char c) {
        signal=c=='Q' || c=='C';
        finish=c=='B' || c=='C';
        power=silent=store=0;
    }

    public static boolean approve(Level level,BlockPos[] pos,int n) {
        clear();
        boolean safe=Closed60.approve(level,pos,n);
        Closed60.clear();
        if (!safe) return false;
        Object token=new Object();
        int low=Integer.MAX_VALUE;
        Direction[] sides=Direction.values();
        for (int i=0;i<n;i++) {
            BlockPos p=pos[i],sink=p.below();
            low=Math.min(low,p.getY()-3);
            var m=level.getBlockEntity(p);
            var b=level.getBlockEntity(sink);
            if (!(m instanceof StonePress.Machine) || m.isRemoved()
                || !(b instanceof BarrelBlockEntity) || b.getClass()!=BarrelBlockEntity.class || b.isRemoved()
                || !level.getBlockState(p.east()).is(Blocks.REDSTONE_BLOCK) || !level.hasNeighborSignal(p)) return false;
            for (Direction side:sides) if (side!=Direction.UP) {
                var q=sink.relative(side);
                if (!level.hasChunkAt(q) || !level.getBlockState(q).is(Blocks.AIR)) return false;
            }
            ((Pass67)m).chronon$grant(token);
            ((Pass67)b).chronon$grant(token);
        }
        floor=low;
        world=level;
        epoch=token;
        return true;
    }

    private static boolean allowed(BlockEntity e) {
        return epoch!=null && ((Pass67)e).chronon$epoch()==epoch && !e.isRemoved() && e.getLevel()==world;
    }
    public static boolean powered(StonePress.Machine m) {
        if (!signal || !allowed(m)) return false;
        power++;
        return true;
    }
    public static boolean progress(StonePress.Machine m) {
        if (!allowed(m)) return false;
        world.blockEntityChanged(m.getBlockPos());
        silent++;
        return true;
    }
    public static boolean commit(BlockEntity b) {
        if (!finish || !allowed(b)) return false;
        world.blockEntityChanged(b.getBlockPos());
        if (b instanceof BarrelBlockEntity) store++;
        else silent++;
        return true;
    }
}
