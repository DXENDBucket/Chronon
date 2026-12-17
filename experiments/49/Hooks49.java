package research.guard;

import research.line.Bench49;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.*;
import org.spongepowered.asm.mixin.injection.callback.*;
import java.io.IOException;

@Mixin(MinecraftServer.class)
abstract class Tick49 {
    @Inject(method="tickServer",at=@At("HEAD"))
    private void head49(CallbackInfo ci) throws IOException { Bench49.head((MinecraftServer)(Object)this); }
    @Inject(method="tickServer",at=@At("RETURN"))
    private void tail49(CallbackInfo ci) throws IOException { Bench49.tail((MinecraftServer)(Object)this); }
    @Inject(method="doRunTask(Lnet/minecraft/server/TickTask;)V",at=@At("RETURN"))
    private void task49(CallbackInfo ci) { Bench49.task(); }
    @Inject(method="saveEverything",at=@At("HEAD"))
    private void save49(CallbackInfoReturnable<Boolean> ci) { Bench49.save(); }
}

@Mixin(ServerLevel.class)
abstract class Level49 {
    @Inject(method="tick",at=@At(value="INVOKE",target="Lnet/minecraft/server/level/ServerLevel;tickBlockEntities()V"))
    private void enter49(CallbackInfo ci) { Bench49.enter(); }
    @Inject(method="tick",at=@At(value="INVOKE",target="Lnet/minecraft/server/level/ServerLevel;tickBlockEntities()V",shift=At.Shift.AFTER))
    private void leave49(CallbackInfo ci) { Bench49.leave(); }
}

// Only loaded in the short verification JVMs. Counts the initial test and the post-listener recheck.
@Mixin(targets="example.line.StonePress$Machine",remap=false)
abstract class Count49 {
    @Inject(method="advance",at=@At("HEAD"))
    private void call49(CallbackInfo ci) { Bench49.calls++; }
    @Inject(method="advance",at=@At(value="INVOKE",target="Lnet/minecraft/world/level/Level;hasNeighborSignal(Lnet/minecraft/core/BlockPos;)Z"),require=2)
    private void signal49(CallbackInfo ci) { Bench49.signals++; }
}
