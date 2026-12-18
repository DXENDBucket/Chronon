package example;
import chronon.live.Module;

public final class Mill implements Module {
    public void install(Plan p) {
        p.mill("STONE","STONE_BRICKS");
        p.mill("DEEPSLATE","DEEPSLATE_BRICKS");
    }
}
