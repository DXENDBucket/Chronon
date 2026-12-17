package research.line;

import java.util.Arrays;
import java.util.List;
import net.minecraft.core.NonNullList;
import net.minecraft.world.item.ItemStack;

/** One bit per non-singleton reference. Never infer emptiness from a mutable stack's count. */
public final class Tracked56 extends NonNullList<ItemStack> {
    private int mask;

    private static List<ItemStack> storage() {
        var values=new ItemStack[27];
        Arrays.fill(values,ItemStack.EMPTY);
        return Arrays.asList(values);
    }

    public Tracked56() { super(storage(),ItemStack.EMPTY); }

    @Override public ItemStack set(int slot,ItemStack next) {
        ItemStack old=super.set(slot,next);
        int bit=1<<slot;
        mask=next==ItemStack.EMPTY?mask&~bit:mask|bit;
        return old;
    }

    @Override public void clear() {
        for (int i=0;i<size();i++) set(i,ItemStack.EMPTY);
    }

    public int mask() { return mask; }
}
