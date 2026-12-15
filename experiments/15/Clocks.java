package research.deadlines.mixin;

import research.deadlines.Save15;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.*;
import net.minecraft.server.players.PlayerList;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.storage.LevelStorageSource;
import net.minecraft.world.level.chunk.storage.*;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Final;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.*;
import org.spongepowered.asm.mixin.injection.callback.*;

import java.util.concurrent.CompletableFuture;

@Mixin(MinecraftServer.class)
abstract class SaveClock {
    @Inject(method="saveEverything", at=@At("HEAD"))
    private void begin15(boolean quiet, boolean flush, boolean force, CallbackInfoReturnable<Boolean> ci) {
        Save15.begin((MinecraftServer)(Object)this, quiet, flush, force);
    }

    @Inject(method="saveEverything", at=@At("RETURN"))
    private void end15(CallbackInfoReturnable<Boolean> ci) {
        Save15.end(ci.getReturnValue());
    }
}

@Mixin(ServerLevel.class)
abstract class LevelClock {
    @Inject(method="save", at=@At("HEAD"))
    private void enter15_0(CallbackInfo ci) { Save15.enter(0); }
    @Inject(method="save", at=@At("RETURN"))
    private void leave15_0(CallbackInfo ci) { Save15.leave(0); }
}

@Mixin(ChunkMap.class)
abstract class MapClock {
    @Shadow @Final private it.unimi.dsi.fastutil.longs.Long2LongMap chunkSaveCooldowns;
    @Inject(method="saveAllChunks", at=@At("HEAD"))
    private void enter15_1(CallbackInfo ci) {
        Save15.observe((ChunkMap)(Object)this, chunkSaveCooldowns);
        Save15.enter(1);
    }
    @Inject(method="saveAllChunks", at=@At("RETURN"))
    private void leave15_1(CallbackInfo ci) { Save15.leave(1); }
}

@Mixin(ChunkSerializer.class)
abstract class SerializeClock {
    @Inject(method="write", at=@At("HEAD"))
    private static void enter15_2(CallbackInfoReturnable<CompoundTag> ci) { Save15.enter(2); }
    @Inject(method="write", at=@At("RETURN"))
    private static void leave15_2(CallbackInfoReturnable<CompoundTag> ci) { Save15.leave(2); }
}

@Mixin(LevelStorageSource.LevelStorageAccess.class)
abstract class DataClock {
    @Inject(method="saveDataTag(Lnet/minecraft/core/RegistryAccess;Lnet/minecraft/world/level/storage/WorldData;Lnet/minecraft/nbt/CompoundTag;)V", at=@At("HEAD"))
    private void enter15_3(CallbackInfo ci) { Save15.enter(3); }
    @Inject(method="saveDataTag(Lnet/minecraft/core/RegistryAccess;Lnet/minecraft/world/level/storage/WorldData;Lnet/minecraft/nbt/CompoundTag;)V", at=@At("RETURN"))
    private void leave15_3(CallbackInfo ci) { Save15.leave(3); }
    @Inject(method="saveLevelData", at=@At("HEAD"))
    private void enter15_4(CallbackInfo ci) { Save15.enter(4); }
    @Inject(method="saveLevelData", at=@At("RETURN"))
    private void leave15_4(CallbackInfo ci) { Save15.leave(4); }
    @Inject(method="saveLevelData", at=@At(value="INVOKE", target="Lnet/minecraft/nbt/NbtIo;writeCompressed(Lnet/minecraft/nbt/CompoundTag;Ljava/nio/file/Path;)V", shift=At.Shift.BEFORE))
    private void enter15_5(CallbackInfo ci) { Save15.enter(5); }
    @Inject(method="saveLevelData", at=@At(value="INVOKE", target="Lnet/minecraft/nbt/NbtIo;writeCompressed(Lnet/minecraft/nbt/CompoundTag;Ljava/nio/file/Path;)V", shift=At.Shift.AFTER))
    private void leave15_5(CallbackInfo ci) { Save15.leave(5); }
    @Inject(method="saveLevelData", at=@At(value="INVOKE", target="Lnet/minecraft/Util;safeReplaceFile(Ljava/nio/file/Path;Ljava/nio/file/Path;Ljava/nio/file/Path;)V", shift=At.Shift.BEFORE))
    private void enter15_6(CallbackInfo ci) { Save15.enter(6); }
    @Inject(method="saveLevelData", at=@At(value="INVOKE", target="Lnet/minecraft/Util;safeReplaceFile(Ljava/nio/file/Path;Ljava/nio/file/Path;Ljava/nio/file/Path;)V", shift=At.Shift.AFTER))
    private void leave15_6(CallbackInfo ci) { Save15.leave(6); }
}

@Mixin(PlayerList.class)
abstract class PlayersClock {
    @Inject(method="saveAll", at=@At("HEAD"))
    private void enter15_7(CallbackInfo ci) { Save15.enter(7); }
    @Inject(method="saveAll", at=@At("RETURN"))
    private void leave15_7(CallbackInfo ci) { Save15.leave(7); }
}

@Mixin(ChunkStorage.class)
abstract class SubmitClock {
    @Inject(method="write", at=@At("HEAD"))
    private void submit15(ChunkPos pos, CompoundTag tag, CallbackInfoReturnable<CompletableFuture<Void>> ci) {
        Save15.schedule(pos, tag);
    }

    @Inject(method="write", at=@At("RETURN"))
    private void future15(ChunkPos pos, CompoundTag tag, CallbackInfoReturnable<CompletableFuture<Void>> ci) {
        Save15.submitted(tag, ci.getReturnValue());
    }
}

@Mixin(RegionFileStorage.class)
abstract class StorageClock {
    @Inject(method="write", at=@At("HEAD"))
    private void start15(ChunkPos pos, CompoundTag tag, CallbackInfo ci) { Save15.storage(tag, true); }

    @Inject(method="write", at=@At("RETURN"))
    private void finish15(ChunkPos pos, CompoundTag tag, CallbackInfo ci) { Save15.storage(tag, false); }
}
