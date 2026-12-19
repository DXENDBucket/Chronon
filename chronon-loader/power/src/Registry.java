package chronon.live;

import java.io.*;
import java.net.*;
import java.nio.file.*;
import java.util.*;
import java.util.jar.JarFile;

/** Resolve before provider initialization. Trusted local jars, not a sandbox. */
final class Registry implements Module.Plan {
    record Cell(int x,int y,int z) {}
    record Entry(String id,Set<String> after,String provider,Path path) {}
    record Recipe(String raw,String fired,String product) {}
    record Rules(Cell[] cells,Recipe[] recipes,Module.Gate gate,Module.Observer observer,Trunk trunk,Module.Select selector,
                 Module.Source source,Module.Recipe recipe) {}
    record Trunk(String conductor,String auxiliaryFuel,Module.Link link) {}
    private final List<Cell> cells=new ArrayList<>();
    private boolean locked;
    private final Map<String,String> kiln=new LinkedHashMap<>();
    private final Map<String,String> mill=new HashMap<>();
    private Trunk cable;
    private Module.Select selector;
    private Module.Source source;
    private Module.Recipe recipe;
    public void dynamo(Module.Source pick) {
        open();
        if(selector==null || source!=null) throw new IllegalStateException("dynamo");
        source=Objects.requireNonNull(pick);
    }
    public void sequencer(Module.Recipe pick) {
        open();
        if(source==null || recipe!=null) throw new IllegalStateException("sequencer");
        recipe=Objects.requireNonNull(pick);
    }
    public void warehouse(Module.Select select) {
        open();
        if(cable==null || selector!=null) throw new IllegalStateException("warehouse");
        selector=Objects.requireNonNull(select);
    }
    public void trunk(String conductor,String auxiliaryFuel,Module.Link link) {
        open();
        if(cable!=null || cells.size()!=4 || !"WAXED_COPPER_BLOCK".equals(conductor) ||
           !"CHARCOAL".equals(auxiliaryFuel)) throw new IllegalArgumentException("unsupported trunk");
        cable=new Trunk(conductor,auxiliaryFuel,Objects.requireNonNull(link));
    }
    private Module.Gate gate;
    private Module.Observer panel;
    private final Thread owner=Thread.currentThread();

    private void open() {
        if (locked || Thread.currentThread()!=owner) throw new IllegalStateException("closed registry");
    }
    // Validate the whole graph before touching the world. Format 9 fixes the
    // order, reagent cost and outputs, so persisted material codes stay stable.
    public void kiln(String raw,String fuel,String fired) {
        open();
        if (!"COAL".equals(fuel) || kiln.putIfAbsent(fired,raw)!=null)
            throw new IllegalArgumentException("duplicate or unsupported kiln");
    }
    public void mill(String fired,String product) {
        open();
        if (!kiln.containsKey(fired) || mill.putIfAbsent(fired,product)!=null)
            throw new IllegalArgumentException("missing or duplicate mill input");
    }
    private Recipe[] recipes() {
        var recipes=kiln.entrySet().stream().map(e->new Recipe(e.getValue(),e.getKey(),mill.get(e.getKey())))
            .toArray(Recipe[]::new);
        if (!Arrays.equals(recipes,new Recipe[]{
            new Recipe("COBBLESTONE","STONE","STONE_BRICKS"),
            new Recipe("COBBLED_DEEPSLATE","DEEPSLATE","DEEPSLATE_BRICKS")}))
            throw new IllegalArgumentException("unsupported recipe graph");
        return recipes;
    }
    public void interlock(Module.Gate g) {
        open();
        if (mill.size()!=2 || gate!=null) throw new IllegalStateException("interlock");
        gate=Objects.requireNonNull(g);
    }
    public void observe(Module.Observer o) {
        open();
        if (gate==null || panel!=null) throw new IllegalStateException("observer");
        panel=Objects.requireNonNull(o);
    }
    public void port(int x,int y,int z) {
        open();
        if (panel==null || cells.size()>=64) throw new IllegalStateException("port");
        for(var c:cells)
            if(c.y==y && c.z==z && Math.abs((long)c.x-x)<=2) throw new IllegalArgumentException("overlap");
        cells.add(new Cell(x,y,z));
    }

    static List<Entry> sorted(Collection<Entry> entries) {
        var result=new ArrayList<Entry>();
        var remaining=new TreeMap<String,Entry>();
        for (Entry e:entries) {
            if (!e.id.matches("[a-z][a-z0-9_]*") || remaining.putIfAbsent(e.id,e)!=null)
                throw new IllegalArgumentException("bad module id "+e.id);
        }
        for (Entry e:entries)
            if (!remaining.keySet().containsAll(e.after)) throw new IllegalArgumentException("missing dependency "+e.id);
        while (!remaining.isEmpty()) {
            var e=remaining.values().stream().filter(x->Collections.disjoint(x.after,remaining.keySet()))
                .findFirst().orElseThrow(()->new IllegalArgumentException("module cycle "+remaining.keySet()));
            result.add(remaining.remove(e.id));
        }
        return result;
    }

    static Rules load() throws Exception {
        var entries=new ArrayList<Entry>();
        var urls=new ArrayList<URL>();
        try(var paths=Files.list(Path.of("mods"))) {
            for (var file:paths.sorted().toList()) {
                if (!file.getFileName().toString().endsWith(".jar")) continue;
                var real=file.toRealPath();
                try(var jar=new JarFile(real.toFile())) {
                    var p=new Properties();
                    try(var in=jar.getInputStream(jar.getJarEntry("META-INF/chronon.properties"))){p.load(in);}
                    if (!"9".equals(p.getProperty("api"))) throw new IOException("module API "+file);
                    String after=p.getProperty("after","");
                    entries.add(new Entry(p.getProperty("id"),after.isEmpty()?Set.of():Set.of(after.split(",",-1)),
                                          p.getProperty("provider"),real));
                }
                urls.add(real.toUri().toURL());
            }
        }
        var order=sorted(entries);
        var registry=new Registry();
        var loader=new URLClassLoader(urls.toArray(URL[]::new),Module.class.getClassLoader());
        {
            for (var e:order) {
                var type=Class.forName(e.provider,false,loader).asSubclass(Module.class);
                if (type.getClassLoader()!=loader ||
                    !e.path.equals(Path.of(type.getProtectionDomain().getCodeSource().getLocation().toURI()).toRealPath()))
                    throw new IOException("foreign entry "+e.id);
                type.getConstructor().newInstance().install(registry);
                System.out.println("LIVE module="+e.id+" provider="+e.provider);
            }
        }
        registry.locked=true;
        if (registry.recipe==null || registry.selector==null || registry.cable==null || registry.panel==null || registry.cells.size()!=4) throw new IOException("incomplete workshop");
        return new Rules(registry.cells.toArray(Cell[]::new),registry.recipes(),registry.gate,registry.panel,registry.cable,registry.selector,
                         registry.source,registry.recipe);
    }
}
