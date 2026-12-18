package research.line;

import net.minecraft.core.HolderLookup;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.world.item.*;
import net.minecraft.world.level.ItemLike;
import net.minecraft.world.level.block.entity.BarrelBlockEntity;
import static research.line.Bench49.*;

/** Restricted to a certified synchronous run of initially empty, privately owned stone sinks. */
public final class Sink141 {
    private static final ItemStack[] samples=new ItemStack[65];
    private static Thread owner;
    private static int rounds,front;
    static int products,exports,items,retired,checks;

    private Sink141() {}
    private static Tracked56 list(BarrelBlockEntity b) {
        return ((Prefix118.Holder)(Object)b).chronon$slots();
    }
    private static void thread() {
        check(owner==Thread.currentThread(),"wrong inventory thread");
    }
    public static boolean active() { return owner!=null; }
    static void admit(boolean enable) {
        check(!active(),"already active");
        if (!enable) return;
        samples[0]=ItemStack.EMPTY;
        for (int i=1;i<=64;i++) samples[i]=new ItemStack(Items.STONE,i);
        for (int i=0;i<live;i++) {
            var b=out[i];
            var s=list(b);
            check(s!=null && s.lane<0 && s.size()==27 && s.mask()==0 && Epoch67.allowed(b)
                    && b.getLootTable()==null && b.getMaxStackSize(samples[1])==64,"ineligible barrel");
            s.lane=i;
        }
        rounds=front=0;
        owner=Thread.currentThread();
    }
    static void begin() { products=exports=items=retired=checks=0; }
    static int total(int i) { return rounds+(i<front?1:0); }
    private static int portion(int n,int slot) { return Math.clamp(n-64*slot,0,64); }
    public static int first(BarrelBlockEntity b) {
        thread();
        if (out[front]!=b) {
            release();
            return -2;
        }
        return rounds==27*64?-1:rounds>>>6;
    }
    // This private expression is used only by advance().getCount(). Never return a sample via Container.
    public static ItemStack read(BarrelBlockEntity b,int slot) {
        if (!active()) return b.getItem(slot);
        check(out[front]==b && slot==rounds>>>6,"output read");
        return samples[rounds&63];
    }
    public static ItemStack make(ItemLike item,int count) {
        if (!active()) return new ItemStack(item,count);
        check(item==Items.STONE && count==1+(rounds&63),"payload");
        return samples[count];
    }
    public static void put(BarrelBlockEntity b,int slot,ItemStack item) {
        if (!active()) { Prefix118.put(b,slot,item); return; }
        thread();
        check(out[front]==b && slot==rounds>>>6 && item==samples[1+(rounds&63)],"publication order");
        if (++front==live) { front=0; rounds++; }
        products++;
        b.setChanged(); // counterpart of BaseContainerBlockEntity.setItem; the caller also marks.
    }

    public static void expose(Tracked56 s) {
        if (active() && s.lane>=0) release();
    }
    public static void release() {
        if (!active()) return;
        thread();
        for (int i=0;i<live;i++) {
            Tracked56 s=list(out[i]);
            check(s.lane==i,"changed backing");
            s.lane=-1;
            check(s.mask()==0,"unexpected items");
            int left=total(i);
            for (int slot=0;left>0;slot++,left-=64)
                s.set(slot,new ItemStack(Items.STONE,Math.min(left,64)));
        }
        retired+=live;
        owner=null;
    }

    public static boolean save(Tracked56 s,CompoundTag tag,HolderLookup.Provider provider) {
        if (!active() || s.lane<0) return false;
        thread();
        int count=total(s.lane);
        ListTag all=new ListTag();
        for (int j=0;count>0;j++,count-=64) {
            var entry=new CompoundTag();
            entry.putByte("Slot",(byte)j);
            ItemStack sample=samples[Math.min(64,count)];
            all.add(Cut128.inside()?Palette124.save(sample,provider,entry):sample.save(provider,entry));
            items++;
        }
        tag.put("Items",all);
        exports++;
        return true;
    }

    // A bounded, read-only observer. Physical access in the baseline must not invalidate the full-slot proof.
    static void inspect(int index,int expected) {
        Prefix118.inspecting=true;
        try {
            for (int slot=0;slot<27;slot++) {
                int n=portion(expected,slot);
                if (active()) {
                    check(portion(total(index),slot)==n,"virtual contents");
                } else {
                    var stack=out[index].getItem(slot);
                    check(n==stack.getCount() && (n==0 || stack.is(Items.STONE)
                            && stack.getComponentsPatch().isEmpty()),"physical contents");
                }
            }
            checks++;
        } finally { Prefix118.inspecting=false; }
    }
}
