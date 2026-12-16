package research.deadlines.mixin;

import java.io.*;
import java.nio.file.*;
import java.util.function.BooleanSupplier;
import net.minecraft.nbt.*;
import net.minecraft.server.MinecraftServer;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.*;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import research.deadlines.Switch28;
import research.deadlines.Save15;

@Mixin(MinecraftServer.class)
abstract class Tick28 {
    @Inject(method="tickServer", at=@At("HEAD"))
    private void begin28(BooleanSupplier budget, CallbackInfo ci) throws IOException {
        var server=(MinecraftServer)(Object)this;
        if (server.getTickCount()==0) Switch28.init();
        Save15.head(server);
    }

    @Inject(method="tickServer", at=@At("RETURN"))
    private void end28(BooleanSupplier budget, CallbackInfo ci) throws IOException {
        var server=(MinecraftServer)(Object)this;
        Save15.tail(server);
        Switch28.after(server.getTickCount());
    }
}

@Mixin(NbtIo.class)
abstract class Output28 {
    @Redirect(method="writeCompressed(Lnet/minecraft/nbt/CompoundTag;Ljava/nio/file/Path;)V",
        at=@At(value="INVOKE",target="Ljava/nio/file/Files;newOutputStream(Ljava/nio/file/Path;[Ljava/nio/file/OpenOption;)Ljava/io/OutputStream;"))
    private static OutputStream open28(Path path,OpenOption[] options,CompoundTag tag,Path original) throws IOException {
        return Switch28.wrap(Files.newOutputStream(path,options),tag);
    }
}
