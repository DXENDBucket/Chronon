package example;

import chronon.live.Module;

public final class Warehouse implements Module {
    public void install(Plan plan) {
        plan.warehouse((filter,stone,slate)->{
            if(filter!=2 && stone>0) return 1;
            if(filter!=1 && slate>0) return 2;
            return 0;
        });
    }
}
