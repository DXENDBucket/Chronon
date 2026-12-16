package research.deadlines;

import java.io.IOException;
import java.nio.file.*;
import jdk.jfr.*;
import jdk.jfr.consumer.*;

/** Additional process only. Keep JFR and paths private to the disposable server. */
public final class Diagnostic43 {
    @Name("chronon.Tick43")
    @StackTrace(false)
    public static final class Span extends Event { public int tick; }
    static Recording rec;
    static Span sample;

    static void init() {
        rec=new Recording();
        rec.enable(Span.class).withoutThreshold().withoutStackTrace();
        for (var name:new String[]{"FileWrite","FileForce","GCPhasePause","DataLoss"})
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

    static void dump() throws IOException {
        var path=Path.of("events.jfr");
        rec.stop();
        rec.dump(path);
        rec.close();
        try (var file=new RecordingFile(path); var out=Files.newBufferedWriter(Path.of("events.csv"))) {
            out.write("event,tick,start,duration,target,bytes\n");
            while (file.hasMoreEvents()) {
                var e=file.readEvent();
                String name=e.getEventType().getName(),kind="-";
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
                var time=e.getStartTime();
                long start=time.getEpochSecond()*1_000_000_000L+time.getNano();
                out.write(name+","+tick+","+start+","+e.getDuration().toNanos()+","+kind+","+bytes+"\n");
            }
        }
        System.out.println("JFR43_OK");
    }
}
