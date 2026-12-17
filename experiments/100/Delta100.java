package research.line;

import example.line.StonePress;
import net.minecraft.core.Direction;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.HopperBlock;
import net.minecraft.world.level.block.entity.*;
import net.neoforged.neoforge.capabilities.Capabilities;
import static research.line.Bench49.*;

final class Delta100 {
    static int hits;
    private static boolean enabled;

    static void bind(Level w,int n) {
        enabled=false;
        for (int i=0;i<n;i++) {
            if (w.getCapability(Capabilities.ItemHandler.BLOCK,pos[i],Direction.UP)!=null ||
                ((Link65)(Object)hoppers[i]).chronon$source()!=in[i]) return;
        }
        enabled=true;
    }

    static boolean move(Level level,int i,HopperBlockEntity h,StonePress.Machine m) {
        var clock=(Pipe100)(Object)h;
        if (!enabled || !clock.chronon$ready() || !m.isEmpty() ||
                !h.getBlockState().getValue(HopperBlock.ENABLED) || h.getLootTable()!=null) return false;
        BarrelBlockEntity b=in[i];
        if (b.isRemoved() || b.getLootTable()!=null || m.isRemoved()) return false;
        var cargo=h.getItem(0);
        if (cargo.getCount()!=1 || !cargo.is(Items.COBBLESTONE) || !cargo.getComponentsPatch().isEmpty()
                || !m.canPlaceItemThroughFace(0,cargo,Direction.UP)) return false;
        var source=b.getItem(0);
        if (source.isEmpty() || !source.is(Items.COBBLESTONE) || source.getCount()>64 ||
                !source.getComponentsPatch().isEmpty() || !h.canPlaceItem(0,source)) return false;
        // No mod callbacks inside this exact transfer. All refusals are before the first write.
        long time=level.getGameTime();
        clock.chronon$step(time,0);
        m.setItem(0,h.removeItem(0,1));
        m.setChanged();
        m.setChanged();
        var fresh=b.removeItem(0,1);
        b.setChanged();
        h.setItem(0,fresh);
        h.setChanged();
        clock.chronon$step(time,8);
        if (!Flow83.commit(h)) throw new AssertionError("lost binding during transfer");
        hits++;
        return true;
    }

    private Delta100() {}
}
