package research.deadlines.mixin;

import java.io.IOException;
import java.util.function.BooleanSupplier;
import net.minecraft.nbt.NbtIo;
import net.minecraft.server.MinecraftServer;
import net.minecraft.world.level.storage.LevelStorageSource;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.*;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import research.deadlines.Save15;
import research.deadlines.Trace26;

@Mixin(MinecraftServer.class)
abstract class Tick26 {
    @Inject(method="tickServer", at=@At("HEAD"))
    private void begin26(BooleanSupplier budget, CallbackInfo ci) throws IOException {
        var server=(MinecraftServer)(Object)this;
        Trace26.before(server.getTickCount()+1);
        Save15.head(server);
        Trace26.afterSave();
    }

    @Inject(method="tickServer", at=@At("RETURN"))
    private void end26(BooleanSupplier budget, CallbackInfo ci) throws IOException {
        var server=(MinecraftServer)(Object)this;
        Save15.tail(server);
        Trace26.after(server.getTickCount());
    }
}

@Mixin(LevelStorageSource.LevelStorageAccess.class)
abstract class Create26 {
    private static final String TEMP26="Ljava/nio/file/Files;createTempFile(Ljava/nio/file/Path;Ljava/lang/String;Ljava/lang/String;[Ljava/nio/file/attribute/FileAttribute;)Ljava/nio/file/Path;";
    @Inject(method="saveLevelData",at=@At(value="INVOKE",target=TEMP26,shift=At.Shift.BEFORE))
    private void create26(CallbackInfo ci) { Trace26.mark(0); }
    @Inject(method="saveLevelData",at=@At(value="INVOKE",target=TEMP26,shift=At.Shift.AFTER))
    private void created26(CallbackInfo ci) { Trace26.mark(1); }
}

@Mixin(NbtIo.class)
abstract class Open26 {
    private static final String WRITE26="writeCompressed(Lnet/minecraft/nbt/CompoundTag;Ljava/nio/file/Path;)V";
    private static final String OPEN26="Ljava/nio/file/Files;newOutputStream(Ljava/nio/file/Path;[Ljava/nio/file/OpenOption;)Ljava/io/OutputStream;";
    @Inject(method=WRITE26,at=@At(value="INVOKE",target=OPEN26,shift=At.Shift.BEFORE))
    private static void open26(CallbackInfo ci) { Trace26.mark(2); }
    @Inject(method=WRITE26,at=@At(value="INVOKE",target=OPEN26,shift=At.Shift.AFTER))
    private static void opened26(CallbackInfo ci) { Trace26.mark(3); }
}
