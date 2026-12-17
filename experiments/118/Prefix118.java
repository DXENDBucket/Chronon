package research.line;

import net.minecraft.world.item.*;
import net.minecraft.world.level.block.entity.BarrelBlockEntity;

/** Only trust a freshly constructed stack whose only owner is a closed, certified output barrel. */
public final class Prefix118 {
    public interface Holder { Tracked56 chronon$slots(); }
    public static boolean enabled,blind,inspecting;
    public static int reads,skips;
    public static void reset() { reads=skips=0; }

    public static void put(BarrelBlockEntity b,int slot,ItemStack item) {
        b.setItem(slot,item);
        // Only called at the two controlled allocation sites, never on a caller's ItemStack.
        if (!enabled || item.getCount()!=64 || !item.is(Items.STONE) ||
            !item.getComponentsPatch().isEmpty() || !Epoch67.allowed(b) || b.getLootTable()!=null) return;
        var slots=((Holder)(Object)b).chronon$slots();
        if (slots!=null && b.getMaxStackSize(item)==64) slots.claim(slot,item);
    }

    public static int first(BarrelBlockEntity b) {
        if (!enabled || !Epoch67.allowed(b) || b.getLootTable()!=null) return 0;
        var slots=((Holder)(Object)b).chronon$slots();
        return slots==null?0:Integer.numberOfTrailingZeros(~slots.full());
    }

    private Prefix118() {}
}
