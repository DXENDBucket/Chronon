package research.guard;

import example.line.StonePress;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.*;
import research.line.Closed60;
import research.line.Gate61;

@Mixin(value=StonePress.Machine.class,remap=false)
abstract class Progress61 {
    @Redirect(method="advance",at=@At(value="INVOKE",ordinal=0,
              target="Lexample/line/StonePress$Machine;setChanged()V"),require=1,allow=1)
    private void progress61(StonePress.Machine machine) {
        if (Gate61.mode!=0 && Closed60.enabled(machine)) {
            Gate61.hits++;
            if (Gate61.mode==2) {
                machine.getLevel().blockEntityChanged(machine.getBlockPos());
                Gate61.skipped++;
                return;
            }
        }
        machine.setChanged();
    }
}
