package chronon.live;

import jdk.jfr.*;
import jdk.jfr.consumer.*;
import java.io.*;
import java.nio.file.*;
import java.time.*;
import java.util.*;

/** No game files, player data, file paths or unfiltered VM events in the output. */
final class Flight227 {
    @Name("chronon.Pulse227") @StackTrace(false)
    static final class Pulse extends Event { long clock,at; }
    @Name("chronon.Region227") @StackTrace(false)
    static final class Region extends Event { int bytes; }
    static Recording recording;
    static final Pulse pulse=new Pulse();
    static final String[] base={"ThreadPark","ThreadSleep","JavaMonitorWait","JavaMonitorEnter",
        "GCPhasePause","SafepointBegin","Compilation","Deoptimization","FileWrite"};
    static final String[] alloc={"ObjectAllocationInNewTLAB","ObjectAllocationOutsideTLAB"};
    static void open() {
        recording=new Recording();
        for(String n:base) recording.enable("jdk."+n).withThreshold(Duration.ZERO).withoutStackTrace();
        for(String n:alloc) recording.enable("jdk."+n).withStackTrace();
        recording.enable(Pulse.class);
        recording.enable(Region.class);
        recording.start();
    }
    static void pulse(long at) {
        pulse.at=at;
        pulse.clock=System.nanoTime();
        pulse.commit();
    }
    static void region(int bytes) {
        Region r=new Region();
        r.bytes=bytes;
        r.commit();
    }

    // Confine frame names to the controlled classes. Omit signatures and captured values.
    static String method(RecordedMethod m) {
        if(m==null) return "";
        String c=m.getType().getName();
        if(!c.matches("chronon\\.live\\.[A-Za-z0-9$]+|MappedAccess|MappedProbe227|aqb|aqs|aqu|jd|dwp|dwi|dwl"))
            return "";
        String n=m.getName();
        return n.matches("[A-Za-z0-9$_<>]+")?c.replace("chronon.live.","")+"."+n:"";
    }
    static String chain(RecordedStackTrace trace) {
        if(trace==null) return "";
        var result=new StringJoiner("|");
        for(var f:trace.getFrames()) {
            String m=method(f.getMethod());
            if(!m.isEmpty()) result.add(m);
        }
        return result.toString();
    }
    static void dump(long origin) {
        Path file=Path.of("hot-local.jfr");
        recording.stop();
        try {
            recording.dump(file);
            recording.close();
            Instant clock=null;
            try(var in=new RecordingFile(file)) {
                while(in.hasMoreEvents()) {
                    var e=in.readEvent();
                    if(!e.getEventType().getName().equals("chronon.Pulse227") || e.getLong("at")!=origin) continue;
                    clock=e.getStartTime().minusNanos(e.getLong("clock")-origin);
                    break;
                }
            }
            Objects.requireNonNull(clock,"JFR origin");
            long id=Thread.currentThread().threadId();
            try(var in=new RecordingFile(file); var out=new PrintWriter("flight227.csv","UTF-8")) {
                out.println("kind,start_ns,end_ns,main,value,detail");
                while(in.hasMoreEvents()) {
                    var e=in.readEvent();
                    String kind=e.getEventType().getName();
                    boolean main=e.getThread()!=null && e.getThread().getJavaThreadId()==id;
                    long t=Duration.between(clock,e.getStartTime()).toNanos();
                    long stop=t+e.getDuration().toNanos();
                    long v=0;
                    String detail="";
                    switch(kind) {
                        case "chronon.Pulse227" -> {
                            v=e.getLong("at")-origin;
                            detail=Long.toString(e.getLong("clock")-origin);
                        }
                        case "chronon.Region227" -> v=e.getInt("bytes");
                        case "jdk.FileWrite" -> {
                            String path=e.getString("path");
                            if(path==null || !(path.endsWith(".mca") || path.endsWith(".mcc"))) continue;
                            detail=path.endsWith(".mcc")?"external":"region";
                            v=e.getLong("bytesWritten");
                        }
                        case "jdk.Compilation" -> {
                            detail=method(e.getValue("method"));
                            v=((Number)e.getValue("compileLevel")).longValue();
                        }
                        case "jdk.Deoptimization" -> detail=method(e.getValue("method"));
                        case "jdk.GCPhasePause","jdk.SafepointBegin" -> {}
                        case "jdk.ThreadPark","jdk.JavaMonitorEnter","jdk.JavaMonitorWait","jdk.ThreadSleep" -> {
                            if(!main || stop<0) continue;
                        }
                        case "jdk.ObjectAllocationInNewTLAB","jdk.ObjectAllocationOutsideTLAB" -> {
                            if(!main || stop<0) continue;
                            v=e.getLong("allocationSize");
                            String type=e.getClass("objectClass").getName();
                            detail=(type.equals("jd")?"jd":type.equals("[B")?"byte[]":type.equals("[I")?"int[]":"other")
                                   +"|"+chain(e.getStackTrace());
                        }
                        default -> { continue; }
                    }
                    out.println(kind.substring(kind.indexOf('.')+1)+","+t+","+stop+","+(main?1:0)+","+v+","+detail);
                }
                if(out.checkError()) throw new IOException();
            }
        } catch(IOException e) { throw new UncheckedIOException(e); }
    }
}
