package research.deadlines.mixin;

import java.io.*;
import net.minecraft.core.HolderLookup;
import net.minecraft.world.level.saveddata.SavedData;
import net.neoforged.neoforge.common.IOUtilities;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.*;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import research.deadlines.Levels46;

@Mixin(SavedData.class)
abstract class Schedule46 {
    @Redirect(method="save(Ljava/io/File;Lnet/minecraft/core/HolderLookup$Provider;)V",
              at=@At(value="INVOKE",target="Lnet/neoforged/neoforge/common/IOUtilities;withIOWorker(Ljava/lang/Runnable;)V"))
    private void enqueue46(Runnable task,File file,HolderLookup.Provider lookup) {
        Levels46.enqueue(file,task);
    }
}

@Mixin(IOUtilities.class)
abstract class Output46 {
    @Redirect(method="atomicWrite",at=@At(value="INVOKE",
              target="Lnet/neoforged/neoforge/common/IOUtilities$WriteCallback;write(Ljava/io/OutputStream;)V"))
    private static void observe46(IOUtilities.WriteCallback callback,OutputStream sink) throws IOException {
        Levels46.observe(callback,sink);
    }

    @Inject(method="atomicWrite",at=@At("RETURN"))
    private static void return46(CallbackInfo ci) { Levels46.returned(); }
}
