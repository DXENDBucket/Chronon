package research.guard;

import net.minecraft.core.NonNullList;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.block.entity.BarrelBlockEntity;
import org.spongepowered.asm.mixin.*;
import org.spongepowered.asm.mixin.gen.Invoker;

/** Test-only access, omitted in timing builds. */
@Mixin(BarrelBlockEntity.class)
public interface Access56 {
    @Invoker("getItems") NonNullList<ItemStack> chronon$get();
    @Invoker("setItems") void chronon$set(NonNullList<ItemStack> value);
}
