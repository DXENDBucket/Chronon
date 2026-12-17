package research.line;

import net.minecraft.world.item.Items;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.entity.BarrelBlockEntity;
import net.minecraft.world.level.block.entity.Hopper;
import net.minecraft.world.level.block.entity.HopperBlockEntity;

public final class Extract88 {
    public static int hits;

    private Extract88() {}

    public static boolean pull(Level w, Hopper hopper) {
        if (w == null || !(hopper instanceof HopperBlockEntity h)
                || h.getClass() != HopperBlockEntity.class || h.isRemoved()
                || h.getLevel() != w || h.getLootTable() != null
                || !(hopper instanceof Link65 link)) return false;

        var b = link.chronon$source();
        if (b == null || b.getClass() != BarrelBlockEntity.class || b.isRemoved()
                || b.getLevel() != w || b.getLootTable() != null
                || !Flow83.matches(w, h, b)) return false;

        var source = b.getItem(0);
        int count = source.getCount();
        if (count < 1 || count > 64 || !source.is(Items.COBBLESTONE)
                || !source.getComponentsPatch().isEmpty()
                || !h.getItem(0).isEmpty()) return false;

        // Preserve the simulated extraction's independent, one-item sample.
        if (!h.canPlaceItem(0, source.copyWithCount(1))) return false;

        // Commit in InvWrapper order. Never fall back after removal begins.
        var item = b.removeItem(0, 1);
        b.setChanged();
        h.setItem(0, item);
        h.setChanged();
        hits++;
        return true;
    }
}
