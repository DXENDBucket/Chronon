package example;

import chronon.live.Module;

public final class Cable implements Module {
    public void install(Plan p) {
        p.trunk("WAXED_COPPER_BLOCK","CHARCOAL",(mode,local,connected)->
            local || connected ? mode : 0);
    }
}
