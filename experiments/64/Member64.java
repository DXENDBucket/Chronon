package research.guard;

import example.line.StonePress;
import org.spongepowered.asm.mixin.*;
import org.spongepowered.asm.mixin.injection.*;
import research.line.Gate61;
import research.line.Lifetime64;
import research.line.Stamp64;
import research.line.Closed60;

@Mixin(value=StonePress.Machine.class,remap=false)
abstract class Member64 implements Stamp64 {
    @Unique private Object chronon$permit;
    public void chronon$tag(Object epoch) { chronon$permit=epoch; }
    public Object chronon$tag() { return chronon$permit; }

    @Redirect(method="advance",at=@At(value="INVOKE",ordinal=0,
              target="Lexample/line/StonePress$Machine;setChanged()V"),require=1,allow=1)
    private void progress64(StonePress.Machine m) {
        if (Gate61.mode!=0) {
            boolean permitted=Lifetime64.field ? Lifetime64.enabled(m) : Closed60.enabled(m);
            if (permitted) {
                Gate61.hits++;
                if (Gate61.mode==2) {
                    m.getLevel().blockEntityChanged(m.getBlockPos());
                    Gate61.skipped++;
                    return;
                }
            }
        }
        m.setChanged();
    }
}
