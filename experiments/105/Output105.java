package research.guard;

import example.line.StonePress;
import net.minecraft.core.BlockPos;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.entity.*;
import org.spongepowered.asm.mixin.*;
import org.spongepowered.asm.mixin.injection.*;
import research.line.*;

@Mixin(value=StonePress.Machine.class,remap=false)
abstract class Output105 implements Era105 {
    @Unique private BarrelBlockEntity chronon$sink;
    public void chronon$bind(BarrelBlockEntity b) { chronon$sink=b; }

    @Redirect(method="advance",at=@At(value="INVOKE",
         target="Lnet/minecraft/world/level/Level;getBlockEntity(Lnet/minecraft/core/BlockPos;)Lnet/minecraft/world/level/block/entity/BlockEntity;"),
         require=3,allow=3)
    private BlockEntity read105(Level w,BlockPos p) {
        var b=chronon$sink;
        if (b!=null && Epoch67.live() && b.getLevel()==w && !b.isRemoved()) {
            var m=(StonePress.Machine)(Object)this;
            if (m.getBlockPos().equals(p) && !m.isRemoved()) {
                Stats.reads++;
                return m;
            }
            if (b.getBlockPos().equals(p)) {
                Stats.reads++;
                return b;
            }
        }
        return w.getBlockEntity(p);
    }
}
