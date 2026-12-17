package research.line;

import net.minecraft.core.HolderLookup;
import net.minecraft.core.component.DataComponents;
import net.minecraft.nbt.*;
import net.minecraft.network.chat.Component;
import net.minecraft.world.item.*;

/** A scratch dictionary for one closed-world chunk cut. Never keep live stacks or mutable tags. */
public final class Palette124 {
    private record Value(HolderLookup.Provider provider, StringTag id, IntTag count) {}
    private static final Value[] entries=new Value[128];
    private static final int[] used=new int[128];
    static int size,hits,miss;
    static boolean active;

    static void reset() {
        while (size>0) entries[used[--size]]=null;
        hits=miss=0;
    }

    public static Tag save(ItemStack stack,HolderLookup.Provider provider,Tag dest) {
        int n=stack.getCount();
        boolean stone=stack.is(Items.STONE);
        if (!active || n<1 || n>64 || (!stone && !stack.is(Items.COBBLESTONE))
                || !stack.getComponentsPatch().isEmpty() || !(dest instanceof CompoundTag slot)
                || slot.size()!=1 || !(slot.get("Slot") instanceof ByteTag)) {
            miss++;
            return stack.save(provider,dest);
        }
        int i=(stone?0:64)+n-1;
        Value prior=entries[i];
        if (prior!=null && prior.provider()==provider) {
            hits++;
            slot.put("id",prior.id());
            slot.put("count",prior.count());
            return slot;
        }
        miss++;
        Tag result=stack.save(provider,dest);
        if (prior==null && result instanceof CompoundTag tag && tag.size()==3
                && tag.get("id") instanceof StringTag id && tag.get("count") instanceof IntTag count
                && count.getAsInt()==n && tag.get("Slot") instanceof ByteTag
                && id.getAsString().equals(stone?"minecraft:stone":"minecraft:cobblestone")) {
            used[size++]=i;
            entries[i]=new Value(provider,id,count);
        }
        return result;
    }

    private static CompoundTag slot(int n) {
        CompoundTag dest=new CompoundTag();
        dest.putByte("Slot",(byte)n);
        return dest;
    }

    static void audit(HolderLookup.Provider p) {
        active=true;
        reset();
        ItemStack a=new ItemStack(Items.STONE,64);
        CompoundTag first=(CompoundTag)save(a,p,slot(0));
        first.putInt("count",2);
        first.putString("id","invalid");
        Tag second=save(a,p,slot(1));
        Bench49.check(second.equals(a.save(p,slot(1))) && hits==1 && miss==1 && second!=first);
        a.shrink(1);
        Bench49.check(save(a,p,slot(1)).equals(a.save(p,slot(1))) && hits==1);
        a.set(DataComponents.CUSTOM_NAME,Component.literal("custom"));
        Bench49.check(save(a,p,slot(2)).equals(a.save(p,slot(2))) && hits==1);
        a=new ItemStack(Items.DIRT,64);
        Bench49.check(save(a,p,slot(22)).equals(a.save(p,slot(22))) && hits==1);
        reset();
        active=false;
    }
}
