package research.guard;

import example.line.StonePress;
import net.minecraft.world.level.block.entity.BarrelBlockEntity;
import org.spongepowered.asm.mixin.*;
import org.spongepowered.asm.mixin.injection.*;
import research.line.Phase103;

/** Only in the sealed measurement world. The sole Before subscriber checks order and reads state. */
@Mixin(value=StonePress.Machine.class,remap=false)
abstract class Direct132 {
    @Shadow private int progress;
    @Shadow private static int room(BarrelBlockEntity b) { throw new AssertionError(); }

    @Redirect(method="advance",at=@At(value="FIELD",target="Lexample/line/StonePress$Machine;progress:I",
              opcode=181,ordinal=0),require=1,allow=1)
    private void complete132(StonePress.Machine machine,int next) {
        if (Phase103.serving) {
            // This is the increment, not the successful completion's reset. Keep both dirty marks.
            if (next!=1) throw new AssertionError("unexpected backing progress");
            Phase103.direct++;
            progress=8;
        } else progress=next;
    }

    @Redirect(method="advance",at=@At(value="INVOKE",
        target="Lexample/line/StonePress$Machine;room(Lnet/minecraft/world/level/block/entity/BarrelBlockEntity;)I"),
        require=2,allow=2)
    private int room132(BarrelBlockEntity barrel) {
        if (!Phase103.serving || !Phase103.reuse) return room(barrel);
        if (Phase103.checked==null) {
            Phase103.checked=barrel;
            return Phase103.slot=room(barrel);
        }
        if (Phase103.checked!=barrel || Phase103.slot<0) throw new AssertionError("unsealed output");
        Phase103.checked=null;
        Phase103.repeats++;
        return Phase103.slot;
    }
}
