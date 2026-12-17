package research.guard;

import java.util.*;
import example.line.StonePress;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.entity.TickingBlockEntity;
import net.minecraft.core.BlockPos;
import org.spongepowered.asm.mixin.*;
import org.spongepowered.asm.mixin.injection.*;
import research.line.*;

@Mixin(value=StonePress.Machine.class,remap=false)
abstract class Machine95 implements Turn95 {
    @Shadow private void advance(Level level,BlockPos pos) { throw new AssertionError(); }
    public void chronon$advance(Level level,BlockPos pos) { advance(level,pos); }
}

@Mixin(Level.class)
abstract class Dispatch95 {
    @Redirect(method="tickBlockEntities",at=@At(value="INVOKE",
        target="Ljava/util/List;iterator()Ljava/util/Iterator;"),require=1,allow=1)
    private Iterator<TickingBlockEntity> run95(List<TickingBlockEntity> list) {
        return Term95.dispatch((Level)(Object)this,list);
    }
}
