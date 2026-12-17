package research.guard;

import net.minecraft.world.level.block.entity.BlockEntity;
import org.spongepowered.asm.mixin.*;
import org.spongepowered.asm.mixin.injection.*;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import research.line.*;

@Mixin(BlockEntity.class)
abstract class Tag67 implements Pass67 {
    @Unique private Object chronon$token;
    public Object chronon$epoch() { return chronon$token; }
    public void chronon$grant(Object value) { chronon$token=value; }

    @Inject(method="setChanged()V",at=@At("HEAD"),cancellable=true)
    private void onDirty67(CallbackInfo ci) {
        if (Epoch67.commit((BlockEntity)(Object)this)) ci.cancel();
    }
}
