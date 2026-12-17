package research.guard;

import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.block.entity.*;
import net.neoforged.neoforge.items.wrapper.InvWrapper;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.*;
import org.spongepowered.asm.mixin.injection.callback.*;
import research.line.Pull52;

// Only the count process loads these two mixins.
@Mixin(HopperBlockEntity.class)
abstract class CountHoppers52 {
    @Inject(method="pushItemsTick",at=@At("HEAD"))
    private static void tick52(CallbackInfo ci) { Pull52.tick(); }

    @Inject(method="suckInItems",at=@At("HEAD"))
    private static void head52(CallbackInfoReturnable<Boolean> ci) { Pull52.begin(); }

    @Inject(method="getSourceContainer",at=@At("HEAD"))
    private static void vanilla52(CallbackInfoReturnable<?> ci) { Pull52.fallback(); }

    @Inject(method="suckInItems",at=@At("RETURN"))
    private static void tail52(CallbackInfoReturnable<Boolean> ci) { Pull52.end(ci.getReturnValue()); }
}

@Mixin(value=InvWrapper.class,remap=false)
abstract class CountSlots52 {
    @Inject(method="extractItem",at=@At("RETURN"))
    private void extract52(int slot,int amount,boolean simulate,CallbackInfoReturnable<ItemStack> ci) {
        Pull52.extracted((InvWrapper)(Object)this,slot,amount,simulate,ci.getReturnValue());
    }
}

// No per-slot hooks in the timing processes.
@Mixin(HopperBlockEntity.class)
abstract class TimePull52 {
    @Inject(method="suckInItems",at=@At("HEAD"))
    private static void head52(CallbackInfoReturnable<Boolean> ci) { Pull52.startClock(); }

    @Inject(method="suckInItems",at=@At("RETURN"))
    private static void tail52(CallbackInfoReturnable<Boolean> ci) { Pull52.stopClock(); }
}
