package research.guard;

import net.minecraft.core.BlockPos;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Block;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.*;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import research.line.Observer60;

@Mixin(Level.class)
abstract class Spy60 {
    @Inject(method="blockEntityChanged",at=@At("HEAD"))
    private void dirty60(BlockPos pos,CallbackInfo ci) { Observer60.count(pos,false); }

    @Inject(method="updateNeighbourForOutputSignal",at=@At("HEAD"))
    private void notify60(BlockPos pos,Block block,CallbackInfo ci) { Observer60.count(pos,true); }
}
