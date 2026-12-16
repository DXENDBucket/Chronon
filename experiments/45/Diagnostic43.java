package research.deadlines;

import java.io.IOException;
import java.nio.file.*;
import jdk.jfr.*;
import jdk.jfr.consumer.*;

/** Experiment 45. Extends the tick and IO events of 43. Keep JFR and paths private to the disposable server. */
public final class Diagnostic43 {
    @Name("chronon.Tick43")
    @StackTrace(false)
    public static final class Span extends Event { public int tick; }
    @Name("chronon.Stage45")
    @StackTrace(false)
    public static final class Stage extends Event { public String kind; }
    static final ThreadLocal<java.util.ArrayDeque<Stage>> stages=ThreadLocal.withInitial(java.util.ArrayDeque::new);
    static long server;
    static Recording rec;
    public static void enter(String kind) {
        Stage s=new Stage();
        s.kind=kind;
        stages.get().push(s);
        s.begin();
    }
    public static void leave() { stages.get().pop().commit(); }

    static Span sample;

    static void init() {
        server=Thread.currentThread().threadId();
        rec=new Recording();
        rec.enable(Stage.class).withoutThreshold().withoutStackTrace();
        rec.enable("jdk.FileForce").withoutThreshold().withStackTrace();
        for (String name:new String[]{"CPULoad","PhysicalMemory"})
            rec.enable("jdk."+name).withPeriod(java.time.Duration.ofSeconds(1)).withoutStackTrace();
        for (String name:new String[]{"ThreadPark","JavaMonitorEnter","JavaMonitorWait","ThreadSleep"})
            rec.enable("jdk."+name).withThreshold(java.time.Duration.ofNanos(100000)).withoutStackTrace();
        rec.enable(Span.class).withoutThreshold().withoutStackTrace();
        for (var name:new String[]{"FileWrite","GCPhasePause","DataLoss"})
            rec.enable("jdk."+name).withoutThreshold().withoutStackTrace();
        rec.start();
    }
    static void begin(int t) {
        sample=new Span();
        sample.tick=t;
        sample.begin();
    }
    static void end() { sample.commit(); }

    static String target(String p) {
        if (p==null) return "other";
        p=p.replace('\\','/');
        if (p.endsWith("/entities/r.6.6.mca")) return "fixture";
        if (p.endsWith(".mca")) {
            if (p.contains("/entities/")) return "entities";
            if (p.contains("/poi/")) return "poi";
            return "terrain";
        }
        if (p.matches(".*[/]level[0-9]+\\.dat")) return "level";
        return "other";
    }

    static String detail(String path) {
        if (path==null) return "null";
        String p=path.replace('\\','/');
        if (!p.endsWith(".neoforge-tmp")) return target(p);
        String dim=p.contains("/DIM-1/")?"nether":p.contains("/DIM1/")?"end":"overworld";
        for (String kind:new String[]{"raids","raids_end","neoforge_data_attachments"})
            if (p.contains("/data/"+kind+".dat")) return dim+"."+kind;
        return "temp";
    }
    static String caller(RecordedEvent e) {
        if (e.getStackTrace()==null) return "none";
        boolean atomic=false;
        for (var frame:e.getStackTrace().getFrames()) {
            if (!frame.isJavaFrame()) continue;
            var m=frame.getMethod();
            String c=m.getType().getName();
            if (c.equals("net.neoforged.neoforge.common.IOUtilities") && m.getName().equals("atomicWrite"))
                atomic=true;
            if (c.equals("net.minecraft.world.level.saveddata.SavedData") && atomic) return "SavedData.atomicWrite";
            if (c.equals("net.minecraft.world.level.chunk.storage.RegionFile")) return "RegionFile";
        }
        return atomic?"atomicWrite":"other";
    }
    static String role(RecordedThread thread) {
        if (thread==null) return "-";
        if (thread.getJavaThreadId()==server) return "server";
        String name=String.valueOf(thread.getJavaName());
        if (name.startsWith("IO-Worker") || name.startsWith("IOWorker")) return "io";
        return name.startsWith("Worker-")?"worker":"other";
    }
    static void dump() throws IOException {
        var path=Path.of("events.jfr");
        rec.stop();
        rec.dump(path);
        rec.close();
        try (var file=new RecordingFile(path); var out=Files.newBufferedWriter(Path.of("events.csv"));
             var detail=Files.newBufferedWriter(Path.of("detail.csv"));
             var system=Files.newBufferedWriter(Path.of("system.csv"))) {
            system.write("start,event,machine,jvm,freeBytes\n");
            detail.write("event,role,thread,start,duration,kind,caller\n");
            out.write("event,tick,start,duration,target,bytes\n");
            while (file.hasMoreEvents()) {
                var e=file.readEvent();
                String name=e.getEventType().getName(),kind="-";
                var instant=e.getStartTime();
                long ns=instant.getEpochSecond()*1_000_000_000L+instant.getNano();
                if (name.equals("jdk.CPULoad"))
                    system.write(ns+",cpu,"+e.getFloat("machineTotal")+","+
                                 (e.getFloat("jvmUser")+e.getFloat("jvmSystem"))+",\n");
                if (name.equals("jdk.PhysicalMemory"))
                    system.write(ns+",memory,,,"+(e.getLong("totalSize")-e.getLong("usedSize"))+"\n");
                if (name.equals("chronon.Stage45") || name.equals("jdk.FileForce") || name.equals("jdk.FileWrite") ||
                    name.startsWith("jdk.Thread") || name.startsWith("jdk.JavaMonitor")) {
                    RecordedThread thread=e.getThread();
                    String who=role(thread);
                    String label=name.equals("chronon.Stage45")?e.getString("kind"):
                                 name.startsWith("jdk.File")?detail(e.getString("path")):"-";
                    if (who.equals("server") || !label.equals("-"))
                        detail.write(name+","+who+","+thread.getJavaThreadId()+","+ns+","+e.getDuration().toNanos()
                                     +","+label+","+(name.equals("jdk.FileForce")?caller(e):"-")+"\n");
                }
                long bytes=0,tick=0;
                switch(name) {
                    case "chronon.Tick43" -> tick=e.getInt("tick");
                    case "jdk.FileWrite","jdk.FileForce" -> {
                        kind=target(e.getString("path"));
                        if (name.equals("jdk.FileWrite")) bytes=e.getLong("bytesWritten");
                    }
                    case "jdk.GCPhasePause" -> {}
                    case "jdk.DataLoss" -> throw new AssertionError("JFR loss");
                    default -> { continue; }
                }
                out.write(name+","+tick+","+ns+","+e.getDuration().toNanos()+","+kind+","+bytes+"\n");
            }
        }
        System.out.println("JFR43_OK");
    }
}
