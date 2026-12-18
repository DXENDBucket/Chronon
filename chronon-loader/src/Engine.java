package chronon.host;

import java.io.IOException;
import java.net.URLClassLoader;
import java.nio.file.Path;
import java.util.*;
import java.util.jar.JarFile;

/** Resolve the trusted providers before the first tick. Only the owner thread can run the plan. */
final class Engine {
    record Entry(String id, Set<String> after, ServiceLoader.Provider<TickModule> provider) {}

    static List<Entry> order(Collection<Entry> entries) {
        Map<String,Entry> remaining = new TreeMap<>();
        for (Entry e : entries) {
            if (!e.id.matches("[a-z][a-z0-9_]*") || remaining.putIfAbsent(e.id,e)!=null)
                throw new IllegalArgumentException("invalid or duplicate module "+e.id);
        }
        for (Entry e : entries) for (String dep : e.after)
            if (!remaining.containsKey(dep)) throw new IllegalArgumentException(e.id+" requires "+dep);
        List<Entry> result = new ArrayList<>();
        while (!remaining.isEmpty()) {
            Entry next = remaining.values().stream()
                .filter(e -> Collections.disjoint(e.after,remaining.keySet())).findFirst()
                .orElseThrow(() -> new IllegalArgumentException("cyclic dependencies "+remaining.keySet()));
            result.add(remaining.remove(next.id));
        }
        return List.copyOf(result);
    }

    private final List<TickModule> plan;
    private World world;
    private boolean entered;

    Engine(URLClassLoader loader) throws Exception {
        List<Entry> entries = new ArrayList<>();
        Set<Path> owners = new HashSet<>();
        for (var provider : ServiceLoader.load(TickModule.class,loader).stream().toList()) {
            Class<?> type = provider.type();
            if (type.getClassLoader()!=loader) throw new IllegalStateException("provider on host path");
            Path owner = Path.of(type.getProtectionDomain().getCodeSource().getLocation().toURI()).toRealPath();
            if (!owners.add(owner)) throw new IllegalArgumentException("one provider per jar "+owner.getFileName());
            Properties props = new Properties();
            try (var jar = new JarFile(owner.toFile())) {
                var file=jar.getJarEntry("META-INF/chronon.properties");
                if (file==null) throw new IOException("missing descriptor "+owner.getFileName());
                try (var in=jar.getInputStream(file)) { props.load(in); }
            }
            if (!"1".equals(props.getProperty("api")) || !type.getName().equals(props.getProperty("provider")))
                throw new IllegalArgumentException("API or provider mismatch "+owner.getFileName());
            String deps=props.getProperty("after","").trim();
            entries.add(new Entry(props.getProperty("id",""),deps.isEmpty()?Set.of():Set.of(deps.split(",",-1)),provider));
        }
        if (owners.isEmpty() || owners.size()!=loader.getURLs().length)
            throw new IllegalArgumentException("missing or duplicate SPI provider");
        plan=order(entries).stream().map(e -> e.provider.get()).toList();
        for (var m:plan) System.out.println("CHRONON module="+m.getClass().getName());
        System.out.println("CHRONON modules="+plan.size());
    }

    void pause(Object server) {
        if (world==null) World.pause(server);
    }

    void tick(Object server) {
        if (entered) throw new IllegalStateException("reentrant tick");
        entered=true;
        try {
            if (world==null) {
                world=new World(server);
                world.setup();
                for (var m:plan) m.install(world);
                System.out.println("CHRONON installed="+plan.size());
            }
            if (!world.running()) return;
            long time=world.time();
            if (!world.begin(time)) return;
            for (var m:plan) m.endTick(world,time);
            world.finish();
        } finally { entered=false; }
    }
}
