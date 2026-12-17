package research.guard;

import example.line.StonePress;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.*;
import research.line.Closed60;

@Mixin(value=StonePress.Machine.class,remap=false)
abstract class Progress60 {
    // The first call follows progress++. The post-commit call remains intact.
    @Redirect(method="advance",at=@At(value="INVOKE",ordinal=0,
              target="Lexample/line/StonePress$Machine;setChanged()V"),require=1,allow=1)
    private void progress60(StonePress.Machine machine) {
        var level=machine.getLevel();
        if (Closed60.enabled(machine)) {
            level.blockEntityChanged(machine.getBlockPos());
        } else {
            machine.setChanged();
        }
    }
}
