package chronon.host;

import java.net.URL;
import java.net.URLClassLoader;
import java.nio.file.Path;
import java.util.List;
import java.util.ServiceLoader;
import net.neoforged.fml.common.Mod;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.event.tick.ServerTickEvent;

/** NeoForge side only. Load the identical native providers outside FML's own mod directory. */
@Mod("chronon_lab")
public final class Bridge {
    private final List<TickModule> modules;
    private World world;

    public Bridge() throws Exception {
        var urls=new URL[]{Path.of("native/gate.jar").toUri().toURL(),Path.of("native/matrix.jar").toUri().toURL()};
        var loader=new URLClassLoader(urls,TickModule.class.getClassLoader());
        modules=ServiceLoader.load(TickModule.class,loader).stream().map(ServiceLoader.Provider::get).toList();
        for (var m:modules) {
            if (m.getClass().getClassLoader()!=loader) throw new IllegalStateException("provider identity");
            System.out.println("CHRONON module="+m.getClass().getName());
        }
        System.out.println("CHRONON modules="+modules.size());
        NeoForge.EVENT_BUS.addListener(this::tick);
        System.out.println("CHRONON tickHook=1 source=ServerTickEvent.Post");
    }

    private void tick(ServerTickEvent.Post tick) {
        var server=tick.getServer();
        if (world==null) {
            var gates=modules.stream().filter(Gate.class::isInstance).map(Gate.class::cast).toList();
            if (gates.size()!=1) throw new IllegalStateException("gate count");
            world=new World(server,gates.getFirst());
            for (var m:modules) m.install(world);
            System.out.println("CHRONON installed="+modules.size());
        }
        if (server.tickRateManager().runsNormally())
            for (var m:modules) m.endTick(world,world.time());
    }
}
