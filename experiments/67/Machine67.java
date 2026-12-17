package research.guard;

import example.line.StonePress;
import net.minecraft.core.BlockPos;
import net.minecraft.world.level.Level;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.*;
import research.line.Epoch67;

@Mixin(value=StonePress.Machine.class,remap=false)
abstract class Machine67 {
    @Redirect(method="advance",at=@At(value="INVOKE",
              target="Lnet/minecraft/world/level/Level;hasNeighborSignal(Lnet/minecraft/core/BlockPos;)Z"),
              require=2,allow=2)
    private boolean powered67(Level w,BlockPos p) {
        return Epoch67.powered((StonePress.Machine)(Object)this) || w.hasNeighborSignal(p);
    }

    @Redirect(method="advance",at=@At(value="INVOKE",ordinal=0,
              target="Lexample/line/StonePress$Machine;setChanged()V"),require=1,allow=1)
    private void advance67(StonePress.Machine m) {
        if (!Epoch67.progress(m)) m.setChanged();
    }
}
