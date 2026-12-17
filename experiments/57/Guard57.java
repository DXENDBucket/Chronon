package research.guard;

import net.minecraft.world.level.block.entity.*;
import net.neoforged.neoforge.items.VanillaInventoryCodeHooks;
import net.neoforged.neoforge.items.wrapper.InvWrapper;
import org.apache.commons.lang3.tuple.Pair;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.*;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;
import research.line.Proof56;

@Mixin(value=VanillaInventoryCodeHooks.class,remap=false)
abstract class Guard57 {
    @Inject(method="lambda$extractHook$0",at=@At("HEAD"),cancellable=true)
    private static void empty57(Hopper dest,Pair<?,?> source,CallbackInfoReturnable<Boolean> ci) {
        Object provider=source.getKey(),owner=source.getValue();
        if (provider==null || provider.getClass()!=InvWrapper.class ||
                owner==null || owner.getClass()!=BarrelBlockEntity.class ||
                ((InvWrapper)provider).getInv()!=owner) return;
        var barrel=(BarrelBlockEntity)owner;
        if (barrel.getLootTable()!=null || !(barrel instanceof Proof56 p)) return;
        int bits=p.chronon$mask56();
        if (bits<0) return;
        for (;bits!=0;bits&=bits-1) {
            int slot=Integer.numberOfTrailingZeros(bits);
            if (!barrel.getItem(slot).isEmpty()) return;
        }
        ci.setReturnValue(Boolean.FALSE);
    }
}
