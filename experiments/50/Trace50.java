package research.line;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.Set;
import jdk.jfr.*;
import jdk.jfr.consumer.*;

/** Diagnostic-only. Emit a trace without absolute timestamps, JVM arguments, paths or stacks. */
public final class Trace50 {
    @Name("chronon.Tick50")
    @StackTrace(false)
    public static final class Span extends Event { public int tick; }
    static final Set<String> WAITS=Set.of("ThreadPark","ThreadSleep","JavaMonitorWait","JavaMonitorEnter");
    static long main;
    static Recording recording;
    static Span current;

    static void start() {
        main=Thread.currentThread().threadId();
        recording=new Recording();
        recording.enable(Span.class).withoutThreshold().withoutStackTrace();
        for (String kind:WAITS)
            recording.enable("jdk."+kind).withThreshold(Duration.ofNanos(100_000)).withoutStackTrace();
        for (String kind:Set.of("Compilation","Deoptimization","GCPhasePause","ExecuteVMOperation",
                                "SafepointBegin","DataLoss"))
            recording.enable("jdk."+kind).withoutThreshold().withoutStackTrace();
        recording.start();
    }

    static void begin(int tick) {
        current=new Span();
        current.tick=tick;
        current.begin();
    }

    static void end() { current.commit(); }

    static String method(RecordedEvent e) {
        RecordedMethod m=e.getValue("method");
        if (m==null) return "-";
        String owner=m.getType().getName();
        if (!owner.startsWith("net.minecraft.") && !owner.startsWith("example.line.")
                && !owner.startsWith("research.line.")) return "other";
        int suffix=owner.indexOf('/');
        if (suffix>0) owner=owner.substring(0,suffix);
        return owner+"."+m.getName();
    }

    static void finish() throws IOException {
        Path path=Path.of("diagnostic.jfr");
        recording.stop();
        var origin=recording.getStartTime();
        recording.dump(path);
        recording.close();
        int count=0;
        try (var file=new RecordingFile(path); var out=Files.newBufferedWriter(Path.of("events.csv"))) {
            out.write("event,start_ns,duration_ns,server,tick,id,method,compiler,level,success,osr,reason,action,bci\n");
            while (file.hasMoreEvents()) {
                RecordedEvent e=file.readEvent();
                String kind=e.getEventType().getName().substring(e.getEventType().getName().lastIndexOf('.')+1);
                boolean server=e.getThread()!=null && e.getThread().getJavaThreadId()==main;
                String label="-",compiler="-",reason="-",action="-";
                int tick=0,id=-1,level=-1,ok=-1,osr=-1,bci=-1;
                switch (kind) {
                    case "DataLoss" -> throw new AssertionError("JFR loss");
                    case "Tick50" -> {
                        if (!server) throw new AssertionError("wrong thread");
                        tick=e.getInt("tick");
                        count++;
                    }
                    case "Compilation" -> {
                        id=e.getInt("compileId");
                        label=method(e);
                        compiler=e.getString("compiler");
                        level=e.getInt("compileLevel");
                        ok=e.getBoolean(e.hasField("succeded")?"succeded":"succeeded")?1:0;
                        osr=e.getBoolean("isOsr")?1:0;
                    }
                    case "Deoptimization" -> {
                        id=e.getInt("compileId");
                        label=method(e);
                        compiler=e.getString("compiler");
                        reason=e.getString("reason");
                        action=e.getString("action");
                        bci=e.getInt("bci");
                    }
                    case "GCPhasePause" -> id=e.getInt("gcId");
                    case "ExecuteVMOperation" -> {
                        if (!e.getBoolean("safepoint")) continue;
                        label=e.getString("operation");
                    }
                    case "SafepointBegin" -> {}
                    default -> { if (!server || !WAITS.contains(kind)) continue; }
                }
                out.write(String.join(",",kind,Long.toString(Duration.between(origin,e.getStartTime()).toNanos()),
                    Long.toString(e.getDuration().toNanos()),server?"1":"0",Integer.toString(tick),Integer.toString(id),
                    label,compiler,Integer.toString(level),Integer.toString(ok),Integer.toString(osr),reason,action,
                    Integer.toString(bci))+"\n");
            }
        }
        if (count!=544) throw new AssertionError("missing ticks "+count);
        System.out.println("TRACE50_OK");
    }
}
