package research.guard;

import example.line.StonePress;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.block.entity.HopperBlockEntity;
import org.spongepowered.asm.mixin.*;
import org.spongepowered.asm.mixin.injection.*;
import org.spongepowered.asm.mixin.injection.callback.*;
import research.line.Phase103;

@Mixin(value=StonePress.Machine.class,remap=false)
abstract class Expose103 implements Phase103.Press {
    @Shadow private int progress;
    public void chronon$work(int work) { progress=work; }

    @Inject(method={"getItem","removeItem","removeItemNoUpdate"},at=@At("HEAD"),require=3)
    private void read103(CallbackInfoReturnable<ItemStack> ci) { Phase103.escape(); }

    @Inject(method={"setItem","clearContent","loadAdditional"},at=@At("HEAD"),require=3)
    private void write103(CallbackInfo ci) { Phase103.escape(); }
}

@Mixin(HopperBlockEntity.class)
abstract class Cool103 {
    @Inject(method={"setCooldown","loadAdditional"},at=@At("HEAD"),require=2)
    private void clock103(CallbackInfo ci) { Phase103.escape(); }
}
