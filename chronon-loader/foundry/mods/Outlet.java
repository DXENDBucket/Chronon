package example;

import chronon.live.Module;

public final class Outlet implements Module {
    public void install(Plan p) {
        for(int z:new int[]{4,10,2,12}) p.port(7,-60,z);
    }
}
