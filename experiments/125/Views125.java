package research.guard;

import example.line.StonePress;
import net.minecraft.world.level.block.entity.*;
import org.spongepowered.asm.mixin.*;
import org.spongepowered.asm.mixin.injection.*;
import research.line.Phase103;

@Mixin(value=StonePress.Machine.class,remap=false)
abstract class Work125 implements Phase103.Raw {
    @Shadow private int progress;
    public int chronon$stale() { return progress; }

    @Redirect(method={"progress","saveAdditional"},at=@At(value="FIELD",
        target="Lexample/line/StonePress$Machine;progress:I"),require=2,allow=2)
    private int read(StonePress.Machine m) {
        int work=Phase103.value(m);
        return work<0?progress:work;
    }
}

@Mixin(HopperBlockEntity.class)
abstract class View125 implements Phase103.Raw {
    @Shadow private int cooldownTime;
    @Shadow private long tickedGameTime;
    public int chronon$stale() { return cooldownTime; }

    @Redirect(method={"saveAdditional","isOnCooldown","isOnCustomCooldown"},at=@At(value="FIELD",
        target="Lnet/minecraft/world/level/block/entity/HopperBlockEntity;cooldownTime:I"),require=3,allow=3)
    private int cool(HopperBlockEntity h) { return Phase103.cool(h,cooldownTime); }

    @Redirect(method="getLastUpdateTime",at=@At(value="FIELD",
        target="Lnet/minecraft/world/level/block/entity/HopperBlockEntity;tickedGameTime:J"),require=1,allow=1)
    private long last(HopperBlockEntity h) { return Phase103.time(h,tickedGameTime); }
}
