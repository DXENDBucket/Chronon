package research.guard;

import net.minecraft.core.NonNullList;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.block.entity.BarrelBlockEntity;
import org.spongepowered.asm.mixin.*;
import org.spongepowered.asm.mixin.injection.*;
import research.line.Tracked56;
import research.line.Proof56;

@Mixin(BarrelBlockEntity.class)
abstract class Barrel56 implements Proof56 {
    @Shadow private NonNullList<ItemStack> items;

    @Redirect(method={"<init>","loadAdditional"},at=@At(value="INVOKE",
              target="Lnet/minecraft/core/NonNullList;withSize(ILjava/lang/Object;)Lnet/minecraft/core/NonNullList;"),
              require=2)
    private NonNullList<?> chronon$allocate(int n,Object empty) {
        return n==27 && empty==ItemStack.EMPTY ? new Tracked56() : NonNullList.withSize(n,empty);
    }

    @Override public int chronon$mask56() {
        return items instanceof Tracked56 tracked ? tracked.mask() : -1;
    }
}
