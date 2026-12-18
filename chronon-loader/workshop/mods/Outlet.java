package example;
import chronon.live.Module;

/** Bind a one-way stone outlet. The gate and observer are supplied by other modules. */
public final class Outlet implements Module {
    public void install(Plan plan) {
        plan.outlet(8,-60,7,t->(t&7)==0);
    }
}
