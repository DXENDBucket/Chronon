package example;

import chronon.live.Module;

public final class Dynamo implements Module {
    public void install(Plan plan) {
        plan.dynamo((cost,primary,backup)->primary>=cost?1:backup>=cost?2:0);
    }
}
