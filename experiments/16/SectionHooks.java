package research.deadlines.mixin;

import com.mojang.serialization.Codec;
import com.mojang.serialization.DataResult;
import com.mojang.serialization.DynamicOps;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.Tag;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.chunk.ChunkAccess;
import net.minecraft.world.level.chunk.storage.ChunkSerializer;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.*;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;
import research.deadlines.Sections;

@Mixin(ChunkSerializer.class)
abstract class SectionHooks {
    @Inject(method="write", at=@At("HEAD"))
    private static void open16(ServerLevel level, ChunkAccess chunk, CallbackInfoReturnable<CompoundTag> ci) {
        Sections.begin(chunk);
    }

    @Redirect(method="write", at=@At(value="INVOKE", ordinal=2,
        target="Lcom/mojang/serialization/Codec;encodeStart(Lcom/mojang/serialization/DynamicOps;Ljava/lang/Object;)Lcom/mojang/serialization/DataResult;"))
    private static DataResult<Tag> states16(Codec<Object> codec, DynamicOps<Tag> ops, Object value) {
        return Sections.encode(codec, ops, value, 0);
    }

    @Redirect(method="write", at=@At(value="INVOKE", ordinal=3,
        target="Lcom/mojang/serialization/Codec;encodeStart(Lcom/mojang/serialization/DynamicOps;Ljava/lang/Object;)Lcom/mojang/serialization/DataResult;"))
    private static DataResult<Tag> biomes16(Codec<Object> codec, DynamicOps<Tag> ops, Object value) {
        return Sections.encode(codec, ops, value, 1);
    }

    @Inject(method="write", at=@At("RETURN"))
    private static void close16(CallbackInfoReturnable<CompoundTag> ci) {
        Sections.end(ci.getReturnValue());
    }
}
