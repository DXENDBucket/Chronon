package research.line;

import static research.line.Bench49.*;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.neoforged.neoforge.capabilities.Capabilities;
import net.minecraft.core.Direction;
import net.neoforged.neoforge.items.wrapper.InvWrapper;

/** Read witnesses for an actual first push. Keep stack frames and raw logs out of the data. */
final class Dense99 {
    static int target,source;
    static ItemStack prior,from;
    static int count,trace,path;
    static void start() {
        if (step==0) {
            var push=w.getCapability(Capabilities.ItemHandler.BLOCK,pos[0],Direction.UP);
            var pull=w.getCapability(Capabilities.ItemHandler.BLOCK,pos[0].above(2),Direction.DOWN);
            target=push==null?0:push instanceof net.neoforged.neoforge.items.wrapper.SidedInvWrapper?1:2;
            source=pull!=null && pull.getClass()==InvWrapper.class && ((InvWrapper)pull).getInv()==in[0]?1:0;
        }
        count=trace=path=0;
        prior=hoppers[0].getItem(0);
        from=in[0].getItem(0);
    }

    static void capture(BlockEntity e) {
        if (!active || e!=machines[0] || step!=8) return;
        count++;
        trace=100*trace+hoppers[0].getItem(0).getCount()*10+machines[0].getItem(0).getCount();
        for (var frame:Thread.currentThread().getStackTrace()) {
            String s=frame.getMethodName();
            if (frame.getClassName().contains("SidedInvWrapper")) { path=path*10+4; break; }
            if (s.equals("setItem")) { path=path*10+1; break; }
            if (s.equals("tryMoveInItem")) { path=path*10+2; break; }
            if (s.equals("ejectItems")) { path=path*10+3; break; }
        }
    }

    static long[] after() {
        return new long[]{target,source,count,trace,path,prior.getCount(),from.getCount(),
                machines[0].getItem(0)==prior?1:0,hoppers[0].getItem(0)==from?1:0};
    }
}
