package example;

import chronon.live.Module;

/** Empty the larger matching stock first. Add the eastern loading bay. */
public final class Collector implements Module {
    public void install(Plan plan) {
        plan.collector((a,b)->a<0 && b<0?0:b>a?2:1);
        plan.port(23,-60,7);
    }
}
