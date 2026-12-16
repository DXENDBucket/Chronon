package research.deadlines.mixin;

import static research.deadlines.Diagnostic43.*;

import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.*;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.entity.PersistentEntitySectionManager;
import net.minecraft.world.level.storage.*;
import net.neoforged.neoforge.common.IOUtilities;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.*;
import org.spongepowered.asm.mixin.injection.callback.*;

@Mixin(MinecraftServer.class)
abstract class Save45 {
    @Inject(method="saveEverything", at=@At("HEAD"))
    private void enter45_0(CallbackInfoReturnable<Boolean> ci) {
        enter("save");
    }
    @Inject(method="saveEverything", at=@At("RETURN"))
    private void leave45_0(CallbackInfoReturnable<Boolean> ci) {
        leave();
    }
}

@Mixin(ServerLevel.class)
abstract class Level45 {
    @Inject(method="save", at=@At("HEAD"))
    private void enter45_0(CallbackInfo ci) {
        var dim=((ServerLevel)(Object)this).dimension();
        enter(dim==Level.OVERWORLD?"overworld":dim==Level.NETHER?"nether":dim==Level.END?"end":"other");
    }
    @Inject(method="save", at=@At("RETURN"))
    private void leave45_0(CallbackInfo ci) {
        leave();
    }
}

@Mixin(ChunkMap.class)
abstract class Map45 {
    @Inject(method="saveAllChunks", at=@At("HEAD"))
    private void enter45_0(CallbackInfo ci) {
        enter("chunks");
    }
    @Inject(method="saveAllChunks", at=@At("RETURN"))
    private void leave45_0(CallbackInfo ci) {
        leave();
    }
}

@Mixin(PersistentEntitySectionManager.class)
abstract class Entity45 {
    @Inject(method="saveAll", at=@At("HEAD"))
    private void enter45_0(CallbackInfo ci) {
        enter("entities");
    }
    @Inject(method="saveAll", at=@At("RETURN"))
    private void leave45_0(CallbackInfo ci) {
        leave();
    }
    @Inject(method="autoSave", at=@At("HEAD"))
    private void enter45_1(CallbackInfo ci) {
        enter("entities");
    }
    @Inject(method="autoSave", at=@At("RETURN"))
    private void leave45_1(CallbackInfo ci) {
        leave();
    }
}

@Mixin(DimensionDataStorage.class)
abstract class Storage45 {
    @Inject(method="save", at=@At("HEAD"))
    private void enter45_0(CallbackInfo ci) {
        enter("data");
    }
    @Inject(method="save", at=@At("RETURN"))
    private void leave45_0(CallbackInfo ci) {
        leave();
    }
}

@Mixin(LevelStorageSource.LevelStorageAccess.class)
abstract class Tag45 {
    @Inject(method="saveDataTag(Lnet/minecraft/core/RegistryAccess;Lnet/minecraft/world/level/storage/WorldData;Lnet/minecraft/nbt/CompoundTag;)V", at=@At("HEAD"))
    private void enter45_0(CallbackInfo ci) {
        enter("tag");
    }
    @Inject(method="saveDataTag(Lnet/minecraft/core/RegistryAccess;Lnet/minecraft/world/level/storage/WorldData;Lnet/minecraft/nbt/CompoundTag;)V", at=@At("RETURN"))
    private void leave45_0(CallbackInfo ci) {
        leave();
    }
    @Inject(method="saveLevelData", at=@At("HEAD"))
    private void enter45_1(CallbackInfo ci) {
        enter("levelFile");
    }
    @Inject(method="saveLevelData", at=@At("RETURN"))
    private void leave45_1(CallbackInfo ci) {
        leave();
    }
    @Inject(method="saveLevelData", at=@At(value="INVOKE", target="Lnet/minecraft/nbt/NbtIo;writeCompressed(Lnet/minecraft/nbt/CompoundTag;Ljava/nio/file/Path;)V", shift=At.Shift.BEFORE))
    private void enter45_2(CallbackInfo ci) {
        enter("compress");
    }
    @Inject(method="saveLevelData", at=@At(value="INVOKE", target="Lnet/minecraft/nbt/NbtIo;writeCompressed(Lnet/minecraft/nbt/CompoundTag;Ljava/nio/file/Path;)V", shift=At.Shift.AFTER))
    private void leave45_2(CallbackInfo ci) {
        leave();
    }
    @Inject(method="saveLevelData", at=@At(value="INVOKE", target="Lnet/minecraft/Util;safeReplaceFile(Ljava/nio/file/Path;Ljava/nio/file/Path;Ljava/nio/file/Path;)V", shift=At.Shift.BEFORE))
    private void enter45_3(CallbackInfo ci) {
        enter("replace");
    }
    @Inject(method="saveLevelData", at=@At(value="INVOKE", target="Lnet/minecraft/Util;safeReplaceFile(Ljava/nio/file/Path;Ljava/nio/file/Path;Ljava/nio/file/Path;)V", shift=At.Shift.AFTER))
    private void leave45_3(CallbackInfo ci) {
        leave();
    }
}

@Mixin(IOUtilities.class)
abstract class Worker45 {
    @Inject(method="waitUntilIOWorkerComplete", at=@At("HEAD"))
    private static void enter45_0(CallbackInfo ci) {
        enter("join");
    }
    @Inject(method="waitUntilIOWorkerComplete", at=@At("RETURN"))
    private static void leave45_0(CallbackInfo ci) {
        leave();
    }
    @Inject(method="atomicWrite", at=@At("HEAD"))
    private static void enter45_1(CallbackInfo ci) {
        enter("atomic");
    }
    @Inject(method="atomicWrite", at=@At("RETURN"))
    private static void leave45_1(CallbackInfo ci) {
        leave();
    }
    @Inject(method="atomicWrite", at=@At(value="INVOKE", target="Ljava/nio/file/Files;move(Ljava/nio/file/Path;Ljava/nio/file/Path;[Ljava/nio/file/CopyOption;)Ljava/nio/file/Path;", shift=At.Shift.BEFORE))
    private static void enter45_2(CallbackInfo ci) {
        enter("move");
    }
    @Inject(method="atomicWrite", at=@At(value="INVOKE", target="Ljava/nio/file/Files;move(Ljava/nio/file/Path;Ljava/nio/file/Path;[Ljava/nio/file/CopyOption;)Ljava/nio/file/Path;", shift=At.Shift.AFTER))
    private static void leave45_2(CallbackInfo ci) {
        leave();
    }
    @Inject(method="atomicWrite", at=@At(value="INVOKE", target="Ljava/nio/file/Files;createTempFile(Ljava/nio/file/Path;Ljava/lang/String;Ljava/lang/String;[Ljava/nio/file/attribute/FileAttribute;)Ljava/nio/file/Path;", shift=At.Shift.BEFORE))
    private static void enter45_3(CallbackInfo ci) {
        enter("temp");
    }
    @Inject(method="atomicWrite", at=@At(value="INVOKE", target="Ljava/nio/file/Files;createTempFile(Ljava/nio/file/Path;Ljava/lang/String;Ljava/lang/String;[Ljava/nio/file/attribute/FileAttribute;)Ljava/nio/file/Path;", shift=At.Shift.AFTER))
    private static void leave45_3(CallbackInfo ci) {
        leave();
    }
}
