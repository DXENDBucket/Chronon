package research.line;

import net.minecraft.core.*;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.entity.*;
import net.neoforged.neoforge.capabilities.Capabilities;
import net.neoforged.neoforge.items.wrapper.InvWrapper;

public final class Fast65 {
    /** The ability provider must stay fixed for the duration of a binding. */
    public static void bind(Level w,BlockPos p,HopperBlockEntity hopper) {
        Link65 link=(Link65)(Object)hopper;
        link.chronon$source(null);
        if (hopper.getClass()!=HopperBlockEntity.class || hopper.isRemoved()
                || hopper.getLevel()!=w || !hopper.getBlockPos().equals(p)) return;
        var up=p.above();
        if (!w.hasChunkAt(up)) return;
        var b=w.getBlockEntity(up);
        if (b==null || b.getClass()!=BarrelBlockEntity.class || b.isRemoved()) return;
        var handler=w.getCapability(Capabilities.ItemHandler.BLOCK,up,Direction.DOWN);
        if (handler!=null && handler.getClass()==InvWrapper.class && ((InvWrapper)handler).getInv()==b)
            link.chronon$source((BarrelBlockEntity)b);
    }

    public static boolean empty(Level w,Hopper hopper) {
        if (!(hopper instanceof Link65 link)) return false;
        var b=link.chronon$source();
        if (b==null || b.isRemoved() || b.getLevel()!=w || b.getLootTable()!=null || !(b instanceof Proof56 p))
            return false;
        int mask=p.chronon$mask56();
        if (mask<0) return false;
        for (;mask!=0;mask&=mask-1)
            if (!b.getItem(Integer.numberOfTrailingZeros(mask)).isEmpty()) return false;
        link.chronon$record();
        return true;
    }
    public static int count(HopperBlockEntity h) { return ((Link65)(Object)h).chronon$total(); }
    private Fast65() {}
}
