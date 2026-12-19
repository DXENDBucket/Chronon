package example;

import chronon.live.Module;

public final class Sequencer implements Module {
    public void install(Plan plan) {
        plan.sequencer((mode,stone,slate)->{
            if((mode==0 || mode==1) && stone>0) return 1;
            if((mode==0 || mode==2) && slate>0) return 2;
            return 0;
        });
    }
}
