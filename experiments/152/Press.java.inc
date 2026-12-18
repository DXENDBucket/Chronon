@org.spongepowered.asm.mixin.injection.Inject(method="isEmpty",at=@At("HEAD"),cancellable=true,require=1)
    private void empty152(org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable<Boolean> ci) {
        if (research.line.Stream152.empty((StonePress.Machine)(Object)this)) ci.setReturnValue(true);
    }

    @Redirect(method="saveAdditional",at=@At(value="INVOKE",
        target="Lnet/minecraft/world/ContainerHelper;saveAllItems(Lnet/minecraft/nbt/CompoundTag;Lnet/minecraft/core/NonNullList;Lnet/minecraft/core/HolderLookup$Provider;)Lnet/minecraft/nbt/CompoundTag;"),
        require=1,allow=1)
    private net.minecraft.nbt.CompoundTag save152(net.minecraft.nbt.CompoundTag tag,
            net.minecraft.core.NonNullList<net.minecraft.world.item.ItemStack> original,
            net.minecraft.core.HolderLookup.Provider lookup) {
        if (research.line.Stream152.empty((StonePress.Machine)(Object)this)) {
            tag.put("Items",new net.minecraft.nbt.ListTag());
            return tag;
        }
        return net.minecraft.world.ContainerHelper.saveAllItems(tag,original,lookup);
    }
