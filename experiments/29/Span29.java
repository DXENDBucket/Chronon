package research.deadlines;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import net.minecraft.nbt.CompoundTag;

/** Attached to a target submission by identity. Never published to the game. */
public final class Span29 {
    // Two recorded windows in each JVM. Reserve before running any measured tick.
    static final Span29[] spans=new Span29[2*Save15.COUNT*Save15.SIZE];
    static boolean recording;
    static int count;
    static Span29 current;
    static CompoundTag returned;
    int phase,row,x,z;
    long begin,end,cpu,alloc,queued,start,stop,thread;

    static void init() {
        for (int i=0;i<spans.length;i++) spans[i]=new Span29();
    }

    static void before() {
        if (current!=null || count>=spans.length) throw new AssertionError("nested or extra serializer");
        current=spans[count++];
        current.alloc=Save15.bean.getCurrentThreadAllocatedBytes();
        current.cpu=Save15.bean.getCurrentThreadCpuTime();
    }

    static void after(long a,long b) {
        current.cpu=Save15.bean.getCurrentThreadCpuTime()-current.cpu;
        current.alloc=Save15.bean.getCurrentThreadAllocatedBytes()-current.alloc;
        current.begin=a-Save15.origin;
        current.end=b-Save15.origin;
    }

    public static void result(CompoundTag tag) {
        if (recording && Save15.active) returned=tag;
    }

    static void attach(Save15.Write w) {
        if (current==null || returned==null || returned!=w.tag) throw new AssertionError("serializer tag mismatch");
        current.phase=Save15.phase;
        current.row=w.row;
        current.x=w.pos.x;
        current.z=w.pos.z;
        w.span=current;
        current=null;
        returned=null;
    }

    // Single writer. Called before the original job.ready.complete and pool shutdown.
    void compressed(long q,long a,long b) {
        queued=q-Save15.origin;
        start=a-Save15.origin;
        stop=b-Save15.origin;
        thread=Thread.currentThread().threadId();
    }

    static void dump() throws IOException {
        if (current!=null || count!=spans.length) throw new AssertionError("incomplete span trace "+count);
        StringBuilder csv=new StringBuilder("phase,row,x,z,begin,end,cpu,alloc,queued,start,stop,thread\n");
        for (var s:spans) csv.append(s.phase+","+s.row+","+s.x+","+s.z+","+s.begin+","+s.end+","+s.cpu+","+
                s.alloc+","+s.queued+","+s.start+","+s.stop+","+s.thread+"\n");
        Files.writeString(Path.of("spans.csv"),csv);
        System.out.println("SPANS29_FINISHED");
    }
}
