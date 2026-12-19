package example;

import chronon.live.Module;

/** Send a finished brick to the less occupied accepting cell. */
public final class Splitter implements Module {
    public void install(Plan plan) {
        plan.splitter((a,b)->a<0?(b<0?0:2):b<0 || a<=b?1:2);
    }
}
