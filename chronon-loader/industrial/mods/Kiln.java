package example;
import chronon.live.Module;

public final class Kiln implements Module {
    public void install(Plan p) {
        p.kiln("COBBLESTONE","COAL","STONE");
        p.kiln("COBBLED_DEEPSLATE","COAL","DEEPSLATE");
    }
}
