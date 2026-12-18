package example;
import chronon.live.Module;

/** Each cell uses two real barrels at x-1 and x+1. */
public final class Press implements Module {
    public void install(Plan plan) {
        Clock cadence=t->t%8==0;
        plan.press(7,-60,4,cadence);
        plan.press(7,-60,10,cadence);
    }
}
