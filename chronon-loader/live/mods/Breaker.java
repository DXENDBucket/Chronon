package example;
import chronon.live.Module;

/** Veto the physical press and hold the selected native line on a high signal. */
public final class Breaker implements Module {
    public void install(Plan plan) {
        plan.interlock((cell,powered)->powered);
    }
}
