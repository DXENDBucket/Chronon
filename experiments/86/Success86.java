package research.guard;

import java.util.function.BooleanSupplier;
import net.minecraft.core.BlockPos;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.entity.*;
import net.minecraft.world.level.block.state.BlockState;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.*;
import research.line.Flow83;

@Mixin(HopperBlockEntity.class)
abstract class Success86 extends RandomizableContainerBlockEntity {
    private Success86(BlockEntityType<?> type,BlockPos pos,BlockState state) {
        super(type,pos,state);
    }

    @Redirect(method="tryMoveItems",at=@At(value="INVOKE",
        target="Lnet/minecraft/world/level/block/entity/HopperBlockEntity;setChanged(Lnet/minecraft/world/level/Level;Lnet/minecraft/core/BlockPos;Lnet/minecraft/world/level/block/state/BlockState;)V"),
        require=1,allow=1)
    private static void success86(Level level,BlockPos pos,BlockState state,
                                  Level w,BlockPos p,BlockState s,HopperBlockEntity hopper,
                                  BooleanSupplier input) {
        if (level!=hopper.getLevel() || !pos.equals(hopper.getBlockPos()) || !Flow83.commit(hopper))
            setChanged(level,pos,state);
    }
}
