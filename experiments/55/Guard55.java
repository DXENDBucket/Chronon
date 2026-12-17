package research.guard;

import net.minecraft.world.level.block.entity.*;
import net.neoforged.neoforge.items.VanillaInventoryCodeHooks;
import net.neoforged.neoforge.items.wrapper.InvWrapper;
import org.apache.commons.lang3.tuple.Pair;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.*;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;
import research.line.Gate55;

/** Closed-world experiment only. Unknown handlers and pending loot follow the original loop. */
@Mixin(value=VanillaInventoryCodeHooks.class,remap=false)
abstract class Guard55 {
    @Inject(method="lambda$extractHook$0",at=@At("HEAD"),cancellable=true)
    private static void empty55(Hopper dest,Pair<?,?> source,CallbackInfoReturnable<Boolean> ci) {
        if (!Gate55.enabled) return;
        Object provider=source.getKey(),owner=source.getValue();
        if (provider==null || provider.getClass()!=InvWrapper.class ||
                owner==null || owner.getClass()!=BarrelBlockEntity.class ||
                ((InvWrapper)provider).getInv()!=owner) return;
        BarrelBlockEntity barrel=(BarrelBlockEntity)owner;
        if (barrel.getLootTable()!=null) return;
        if (barrel.isEmpty()) {
            ci.setReturnValue(Boolean.FALSE);
        }
    }
}
