package research.guard;

import net.minecraft.world.item.ItemStack;
import net.neoforged.neoforge.items.wrapper.InvWrapper;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.*;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;
import research.line.Probe57;

@Mixin(value=InvWrapper.class,remap=false)
abstract class Count57 {
    @Inject(method="extractItem",at=@At("RETURN"))
    private void extract57(int slot,int amount,boolean simulate,CallbackInfoReturnable<ItemStack> ci) {
        Probe57.operation(slot,amount,simulate,ci.getReturnValue());
    }
}
