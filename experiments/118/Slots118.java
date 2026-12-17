package research.guard;

import example.line.StonePress;
import net.minecraft.core.HolderLookup;
import net.minecraft.core.NonNullList;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.world.ContainerHelper;
import net.minecraft.world.item.*;
import net.minecraft.world.level.block.entity.BarrelBlockEntity;
import org.spongepowered.asm.mixin.*;
import org.spongepowered.asm.mixin.injection.*;
import org.spongepowered.asm.mixin.injection.callback.*;
import research.line.*;

@Mixin(BarrelBlockEntity.class)
abstract class Slots118 implements Prefix118.Holder {
    @Shadow private NonNullList<ItemStack> items;
    public Tracked56 chronon$slots() { return items instanceof Tracked56 t?t:null; }

    @Redirect(method="saveAdditional",at=@At(value="INVOKE",
        target="Lnet/minecraft/world/ContainerHelper;saveAllItems(Lnet/minecraft/nbt/CompoundTag;Lnet/minecraft/core/NonNullList;Lnet/minecraft/core/HolderLookup$Provider;)Lnet/minecraft/nbt/CompoundTag;"),
        require=1,allow=1)
    private CompoundTag save118(CompoundTag tag,NonNullList<ItemStack> stacks,HolderLookup.Provider lookup) {
        if (!(stacks instanceof Tracked56 t)) return ContainerHelper.saveAllItems(tag,stacks,lookup);
        // Vanilla codec, closed vanilla items, no extension callbacks. No suppression around mod events.
        t.encoding=true;
        try { return ContainerHelper.saveAllItems(tag,stacks,lookup); }
        finally { t.encoding=false; }
    }
}

@Mixin(value=StonePress.Machine.class,remap=false)
abstract class Room118 {
    @Redirect(method="advance",at=@At(value="INVOKE",
        target="Lnet/minecraft/world/level/block/entity/BarrelBlockEntity;setItem(ILnet/minecraft/world/item/ItemStack;)V"),
        require=1,allow=1)
    private void write118(BarrelBlockEntity barrel,int slot,ItemStack stack) {
        Prefix118.put(barrel,slot,stack);
    }

    @Inject(method="room",at=@At("HEAD"),cancellable=true)
    private static void room118(BarrelBlockEntity b,CallbackInfoReturnable<Integer> ci) {
        int start=Prefix118.first(b);
        if (start==0) return;
        Prefix118.reads++;
        Prefix118.skips+=start;
        for (int i=start;i<b.getContainerSize();i++) {
            var s=b.getItem(i);
            if (s.isEmpty() || s.is(Items.STONE) && s.getComponentsPatch().isEmpty() &&
                    s.getCount()<b.getMaxStackSize(s)) {
                ci.setReturnValue(i);
                return;
            }
        }
        ci.setReturnValue(-1);
    }
}
