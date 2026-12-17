package research.guard;

import net.minecraft.core.HolderLookup;
import net.minecraft.nbt.Tag;
import net.minecraft.world.ContainerHelper;
import net.minecraft.world.item.ItemStack;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.*;
import research.line.*;

@Mixin(ContainerHelper.class)
abstract class Save124 {
    @Redirect(method="saveAllItems(Lnet/minecraft/nbt/CompoundTag;Lnet/minecraft/core/NonNullList;ZLnet/minecraft/core/HolderLookup$Provider;)Lnet/minecraft/nbt/CompoundTag;",
        at=@At(value="INVOKE",target="Lnet/minecraft/world/item/ItemStack;save(Lnet/minecraft/core/HolderLookup$Provider;Lnet/minecraft/nbt/Tag;)Lnet/minecraft/nbt/Tag;"),
        require=1, allow=1)
    private static Tag encode(ItemStack stack,HolderLookup.Provider provider,Tag output) {
        if (!Trace123.inside()) return stack.save(provider,output);
        return Palette124.save(stack,provider,output);
    }
}
