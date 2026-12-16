package chronon.mixin;

import chronon.Pace47;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.*;
import net.neoforged.neoforge.event.EventHooks;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.*;
import org.spongepowered.asm.mixin.injection.callback.*;
import java.io.IOException;

@Mixin(MinecraftServer.class)
abstract class Tick47 {
    @Inject(method="tickServer",at=@At("HEAD"))
    private void head47(CallbackInfo ci) throws IOException { Pace47.head((MinecraftServer)(Object)this); }
    @Inject(method="tickServer",at=@At("RETURN"))
    private void tail47(CallbackInfo ci) throws IOException { Pace47.tail((MinecraftServer)(Object)this); }
    @Inject(method="doRunTask(Lnet/minecraft/server/TickTask;)V",at=@At("RETURN"))
    private void task47(CallbackInfo ci) { Pace47.task(); }
    @Inject(method="saveEverything",at=@At("HEAD"))
    private void save47(CallbackInfoReturnable<Boolean> ci) { Pace47.saving(); }
    @Inject(method="saveEverything",at=@At("RETURN"))
    private void saved47(CallbackInfoReturnable<Boolean> ci) { Pace47.saved(); }
}

@Mixin(MinecraftServer.class)
abstract class Children47 {
    @Inject(method="tickChildren",at=@At("HEAD"))
    private void enter47_0(CallbackInfo ci) { Pace47.enter(0); }
    @Inject(method="tickChildren",at=@At("RETURN"))
    private void leave47_0(CallbackInfo ci) { Pace47.leave(0); }
}

@Mixin(ServerLevel.class)
abstract class World47 {
    @Inject(method="tick",at=@At("HEAD"))
    private void enter47_1(CallbackInfo ci) { Pace47.enter(1); }
    @Inject(method="tick",at=@At("RETURN"))
    private void leave47_1(CallbackInfo ci) { Pace47.leave(1); }
    @Inject(method="tick",at=@At(value="INVOKE",target="Lnet/minecraft/world/level/entity/EntityTickList;forEach(Ljava/util/function/Consumer;)V",shift=At.Shift.BEFORE))
    private void enter47_5(CallbackInfo ci) { Pace47.enter(5); }
    @Inject(method="tick",at=@At(value="INVOKE",target="Lnet/minecraft/world/level/entity/EntityTickList;forEach(Ljava/util/function/Consumer;)V",shift=At.Shift.AFTER))
    private void leave47_5(CallbackInfo ci) { Pace47.leave(5); }
    @Inject(method="tick",at=@At(value="INVOKE",target="Lnet/minecraft/server/level/ServerLevel;tickBlockEntities()V",shift=At.Shift.BEFORE))
    private void enter47_6(CallbackInfo ci) { Pace47.enter(6); }
    @Inject(method="tick",at=@At(value="INVOKE",target="Lnet/minecraft/server/level/ServerLevel;tickBlockEntities()V",shift=At.Shift.AFTER))
    private void leave47_6(CallbackInfo ci) { Pace47.leave(6); }
}

@Mixin(ServerChunkCache.class)
abstract class Chunks47 {
    @Inject(method="tick(Ljava/util/function/BooleanSupplier;Z)V",at=@At("HEAD"))
    private void enter47_2(CallbackInfo ci) { Pace47.enter(2); }
    @Inject(method="tick(Ljava/util/function/BooleanSupplier;Z)V",at=@At("RETURN"))
    private void leave47_2(CallbackInfo ci) { Pace47.leave(2); }
    @Inject(method="tickChunks",at=@At("HEAD"))
    private void enter47_3(CallbackInfo ci) { Pace47.enter(3); }
    @Inject(method="tickChunks",at=@At("RETURN"))
    private void leave47_3(CallbackInfo ci) { Pace47.leave(3); }
}

@Mixin(ChunkMap.class)
abstract class Tracking47 {
    @Inject(method="tick()V",at=@At("HEAD"))
    private void enter47_4(CallbackInfo ci) { Pace47.enter(4); }
    @Inject(method="tick()V",at=@At("RETURN"))
    private void leave47_4(CallbackInfo ci) { Pace47.leave(4); }
}

@Mixin(EventHooks.class)
abstract class Hooks47 {
    @Inject(method={"fireLevelTickPre","fireLevelTickPost"},at=@At("HEAD"))
    private static void enter47_7(CallbackInfo ci) { Pace47.enter(7); }
    @Inject(method={"fireLevelTickPre","fireLevelTickPost"},at=@At("RETURN"))
    private static void leave47_7(CallbackInfo ci) { Pace47.leave(7); }
    @Inject(method={"fireServerTickPre","fireServerTickPost"},at=@At("HEAD"))
    private static void enter47_8(CallbackInfo ci) { Pace47.enter(8); }
    @Inject(method={"fireServerTickPre","fireServerTickPost"},at=@At("RETURN"))
    private static void leave47_8(CallbackInfo ci) { Pace47.leave(8); }
}
