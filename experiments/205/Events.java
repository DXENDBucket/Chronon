package chronon.live;

import jdk.jfr.*;
import jdk.jfr.consumer.*;
import java.io.*;
import java.nio.file.*;
import java.time.Duration;
import java.util.*;

/** Emit only host-thread event offsets within the measured call. The raw recording stays local. */
public final class Events {
    @Name("chronon.Interval") @StackTrace(false)
    static final class Interval extends Event { int seq; }
    static final String[] kinds={"ThreadPark","JavaMonitorWait","JavaMonitorEnter","ThreadSleep",
        "FileRead","FileWrite","SocketRead","SocketWrite","ClassLoad","GCPhasePause","SafepointBegin"};
    static Recording rec;
    static Interval interval;
    static int seq;

    static void open() {
        if(!Boolean.getBoolean("events205")) return;
        rec=new Recording();
        for(String k:kinds) rec.enable("jdk."+k).withThreshold(Duration.ZERO).withoutStackTrace();
        rec.enable(Interval.class).withThreshold(Duration.ZERO).withoutStackTrace();
        rec.start();
        interval=new Interval();
    }
    static void start() {
        if(rec==null) return;
        interval.seq=++seq;
        interval.begin();
    }
    static void end() {
        if(rec==null) return;
        interval.end();
        interval.commit();
    }
    static void dump() {
        if(rec==null) return;
        try {
            Path file=Path.of("local.jfr");
            rec.stop();
            rec.dump(file);
            rec.close();
            rec=null;
            var frames=new ArrayList<RecordedEvent>();
            var events=new ArrayList<RecordedEvent>();
            try(RecordingFile input=new RecordingFile(file)) {
                while(input.hasMoreEvents()) {
                    var e=input.readEvent();
                    if(e.getEventType().getName().equals("chronon.Interval")) frames.add(e);
                    else {
                        String kind=e.getEventType().getName();
                        if(kind.equals("jdk.GCPhasePause") || kind.equals("jdk.SafepointBegin") ||
                           (kind.startsWith("jdk.") && e.getThread()!=null &&
                            e.getThread().getJavaThreadId()==Thread.currentThread().threadId())) events.add(e);
                    }
                }
            }
            frames.sort(Comparator.comparing(RecordedEvent::getStartTime));
            events.sort(Comparator.comparing(RecordedEvent::getStartTime));
            try(var out=new PrintWriter("intervals.csv","UTF-8")) {
                out.println("seq,kind,start_ns,end_ns");
                int n=0;
                for(var frame:frames) {
                    long thread=frame.getThread().getJavaThreadId();
                    var origin=frame.getStartTime();
                    long span=frame.getDuration().toNanos();
                    int id=frame.getInt("seq");
                    out.println(id+",frame,0,"+span);
                    while(n<events.size() && events.get(n).getEndTime().isBefore(origin)) n++;
                    for(int i=n;i<events.size();i++) {
                        var e=events.get(i);
                        if(e.getStartTime().isAfter(frame.getEndTime())) break;
                        String type=e.getEventType().getName().substring(4);
                        if(!Arrays.asList(kinds).contains(type)) continue;
                        if(!type.equals("GCPhasePause") && !type.equals("SafepointBegin") &&
                           (e.getThread()==null || e.getThread().getJavaThreadId()!=thread)) continue;
                        long a=Math.max(0,Duration.between(origin,e.getStartTime()).toNanos());
                        long b=Math.min(span,Duration.between(origin,e.getEndTime()).toNanos());
                        if(b>a) out.println(id+","+type+","+a+","+b);
                    }
                }
                if(out.checkError()) throw new IOException();
            }
        } catch(IOException ex) { throw new IllegalStateException(ex); }
    }
}
