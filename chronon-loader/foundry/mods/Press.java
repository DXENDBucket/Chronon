package example;

import chronon.live.Module;

public final class Press implements Module {
    public void install(Plan p) {
        p.press("minecraft:cobblestone","minecraft:stone",8);
    }
}
