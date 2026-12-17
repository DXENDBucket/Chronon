package research.guard;

import example.line.StonePress;
import net.minecraft.core.BlockPos;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.entity.HopperBlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.*;
import org.spongepowered.asm.mixin.injection.callback.*;
import research.line.Stride94;

@Mixin(value=StonePress.Machine.class,remap=false)
abstract class Press94 {
    @Inject(method="advance",at=@At("HEAD"))
    private void on94(Level w,BlockPos p,CallbackInfo ci) { Stride94.start(p); }
    @Inject(method="advance",at=@At("RETURN"))
    private void off94(CallbackInfo ci) { Stride94.end(0); }
}

@Mixin(HopperBlockEntity.class)
abstract class Pipe94 {
    @Inject(method="pushItemsTick",at=@At("HEAD"))
    private static void on94(Level w,BlockPos p,BlockState s,HopperBlockEntity h,CallbackInfo ci) { Stride94.start(p); }
    @Inject(method="pushItemsTick",at=@At("RETURN"))
    private static void off94(CallbackInfo ci) { Stride94.end(1); }
    @Inject(method={"ejectItems","suckInItems"},at=@At("HEAD"),require=2)
    private static void move94(CallbackInfoReturnable<Boolean> ci) { Stride94.enter(); }
    @Inject(method="ejectItems",at=@At("RETURN"))
    private static void push94(CallbackInfoReturnable<Boolean> ci) { Stride94.leave(2); }
    @Inject(method="suckInItems",at=@At("RETURN"))
    private static void pull94(CallbackInfoReturnable<Boolean> ci) { Stride94.leave(3); }
}
