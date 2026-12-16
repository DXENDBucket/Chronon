package research.deadlines;

import java.io.*;
import java.nio.*;
import java.nio.channels.FileChannel;
import java.nio.file.*;
import java.time.Instant;
import jdk.jfr.*;
import jdk.jfr.consumer.*;

/** Record only in the disposable diagnostic JVM. Dump after the last measured window. */
public final class Trace26 {
    @Name("chronon.Clock")
    @StackTrace(false)
    public static final class Clock extends Event {
        public long lo, hi;
    }
    private static Recording rec;
    private static Thread main;
    private static long[] marks;
    private static int next;
    private static final StringBuilder stages=new StringBuilder(
        "tick,metadata_start,metadata_stop,create_start,create_stop,open_start,open_stop,replace_start,replace_stop,thread\n");

    private static long now() { return System.nanoTime()-Save15.origin; }

    // JFR measures the event start inside this bracket. No wall clock conversion in the probe.
    private static void anchor() {
        var e=new Clock();
        long a=now();
        e.begin();
        long b=now();
        e.lo=a;
        e.hi=b;
        e.commit();
    }

    private static void control() throws IOException {
        try (var channel=FileChannel.open(Path.of("control26.bin"),StandardOpenOption.CREATE,StandardOpenOption.WRITE)) {
            if (channel.write(ByteBuffer.wrap(new byte[26]))!=26) throw new AssertionError("control");
            channel.force(true);
        }
    }

    public static void before(int tick) throws IOException {
        if (Save15.FORK<0) return;
        if (tick==35) {
            main=Thread.currentThread();
            rec=new Recording();
            rec.enable(Clock.class).withoutStackTrace().withoutThreshold();
            for (String name:new String[]{"FileWrite","FileForce","GCPhasePause","SafepointBegin","SafepointEnd","DataLoss"})
                rec.enable("jdk."+name).withoutStackTrace().withoutThreshold();
            rec.start();
            anchor();
            control();
            System.out.println("FILE_TRACE_STARTED");
        }
        if (rec!=null && tick%10==0) anchor();
        int d=tick-Save15.FIRST;
        if (d>=0 && d%Save15.PERIOD<Save15.COUNT) {
            marks=new long[4];
            next=0;
        }
    }

    public static void mark(int i) {
        if (Thread.currentThread()!=main || marks==null) return;
        if (i!=next++) throw new AssertionError("out of order file call "+i);
        marks[i]=now();
    }

    public static void afterSave() {
        if (marks==null) return;
        var s=Save15.current;
        if (s==null || s.row<0 || next!=4) throw new AssertionError("missing file calls");
        // Store the stamps for formatting after the timed tick.
        meta=s.starts[3]-Save15.origin;
        metaEnd=meta+s.costs[3];
        replace=s.starts[6]-Save15.origin;
        replaceEnd=replace+s.costs[6];
    }
    private static long meta,metaEnd,replace,replaceEnd;

    public static void after(int tick) throws IOException {
        if (Save15.FORK<0) return;
        if (marks!=null) {
            stages.append(tick).append(',').append(meta).append(',').append(metaEnd);
            for (long t:marks) stages.append(',').append(t);
            stages.append(',').append(replace).append(',').append(replaceEnd).append(',').append(main.threadId()).append('\n');
            marks=null;
        }
        if (tick==Save15.FIRST+Save15.PERIOD*(Save15.WINDOWS-1)+Save15.LENGTH-1) {
            control();
            anchor();
            Path path=Path.of("trace26.jfr");
            rec.stop();
            rec.dump(path);
            rec.close();
            Files.writeString(Path.of("stages.csv"),stages);
            extract(path);
            System.out.println("FILE_TRACE_FINISHED");
        }
    }

    // Remove paths, machine identifiers and unrelated IO before archiving.
    private static void extract(Path path) throws IOException {
        try (RecordingFile file=new RecordingFile(path);
             var out=Files.newBufferedWriter(Path.of("events.csv"))) {
            out.write("event,start,duration,thread,target,value,hi\n");
            while (file.hasMoreEvents()) {
                var e=file.readEvent();
                String name=e.getEventType().getName();
                long value=0,hi=0;
                String target="-";
                switch (name) {
                    case "chronon.Clock" -> {
                        value=e.getLong("lo");
                        hi=e.getLong("hi");
                    }
                    case "jdk.FileWrite", "jdk.FileForce" -> {
                        String p=e.getString("path");
                        if (p==null) continue;
                        String base=p.substring(1+Math.max(p.lastIndexOf('/'),p.lastIndexOf('\\')));
                        if (base.equals("r.6.6.mca")) target="region";
                        else if (base.matches("level[0-9]+\\.dat")) target="level";
                        else if (base.equals("control26.bin")) target="test";
                        else continue;
                        if (name.equals("jdk.FileWrite")) value=e.getLong("bytesWritten");
                    }
                    case "jdk.SafepointBegin","jdk.SafepointEnd" -> value=e.getLong("safepointId");
                    case "jdk.GCPhasePause" -> value=e.getLong("gcId");
                    case "jdk.DataLoss" -> throw new AssertionError("JFR data loss");
                    default -> { continue; }
                }
                Instant t=e.getStartTime();
                long start=1_000_000_000L*t.getEpochSecond()+t.getNano();
                long thread=e.getThread()==null ? -1 : e.getThread().getJavaThreadId();
                out.write(name+","+start+","+e.getDuration().toNanos()+","+thread+","+target+","+value+","+hi+"\n");
            }
        }
    }
}
