package research.guard;

import net.minecraft.core.BlockPos;
import net.minecraft.core.HolderLookup;
import net.minecraft.nbt.*;
import net.minecraft.world.ContainerHelper;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.chunk.ChunkAccess;
import net.minecraft.world.level.chunk.storage.ChunkSerializer;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.*;
import research.line.Trace123;

@Mixin(ChunkSerializer.class)
abstract class Parts123 {
    @Redirect(method="write", at=@At(value="INVOKE",
        target="Lnet/minecraft/world/level/chunk/ChunkAccess;getBlockEntityNbtForSaving(Lnet/minecraft/core/BlockPos;Lnet/minecraft/core/HolderLookup$Provider;)Lnet/minecraft/nbt/CompoundTag;"),
        require=1, allow=1)
    private static CompoundTag block(ChunkAccess c,BlockPos p,HolderLookup.Provider r) {
        if (!Trace123.inside()) return c.getBlockEntityNbtForSaving(p,r);
        long a=System.nanoTime();
        var tag=c.getBlockEntityNbtForSaving(p,r);
        Trace123.blockNs+=System.nanoTime()-a;
        Trace123.blocks++;
        return tag;
    }
}

@Mixin(ContainerHelper.class)
abstract class Items123 {
    @Redirect(method="saveAllItems(Lnet/minecraft/nbt/CompoundTag;Lnet/minecraft/core/NonNullList;ZLnet/minecraft/core/HolderLookup$Provider;)Lnet/minecraft/nbt/CompoundTag;",
        at=@At(value="INVOKE",target="Lnet/minecraft/world/item/ItemStack;save(Lnet/minecraft/core/HolderLookup$Provider;Lnet/minecraft/nbt/Tag;)Lnet/minecraft/nbt/Tag;"),
        require=1, allow=1)
    private static Tag item(ItemStack stack,HolderLookup.Provider r,Tag output) {
        if (!Trace123.inside()) return stack.save(r,output);
        long a=System.nanoTime();
        var tag=stack.save(r,output);
        Trace123.itemNs+=System.nanoTime()-a;
        Trace123.items++;
        return tag;
    }
}
