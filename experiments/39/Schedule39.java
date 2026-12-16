import java.io.*;
import java.nio.*;
import java.nio.channels.FileChannel;
import java.nio.file.*;
import java.util.*;
import static java.nio.file.StandardOpenOption.*;

final class Schedule39 {
    static final StringBuilder windows=new StringBuilder(
        "window,scenario,arm,setup,anchor,closed,decoded,joined,opened,end,cpu,alloc,worker_cpu,worker_alloc,"+
        "heap,gc_count,gc_ms,high_jobs,high_slots,high_bytes,writes,bytes,sha256\n");
    static final StringBuilder ticks=new StringBuilder(
        "window,tick,due,wait_begin,start,encoded,forced,ack,cpu,alloc,wait_cpu,jobs,bytes\n");
    static final StringBuilder jobs=new StringBuilder(
        "window,slot,version,offered,begin,end,outcome\n");
    static long now() { return Sync32.now(); }
    static long cpu() { return Release34.cpu(); }
    static long alloc() { return Release34.alloc(); }

    static Trace38 input(Path fixture,int fork,int scenario) throws IOException {
        int n=switch (scenario) {
            case 0,2 -> 240;
            case 1 -> 40;
            case 3 -> 480;
            default -> throw new IllegalArgumentException();
        };
        var trace=new Trace38(fixture,fork,n);
        if (scenario==2) {
            int[] offsets=new int[1024];
            for (var line:Files.readAllLines(fixture.resolve("fields.csv")).subList(1,481)) {
                var row=line.split(",");
                offsets[Integer.parseInt(row[1])]=Integer.parseInt(row[5]);
            }
            var groups=trace.input.clone();
            for (int t=0;t<12;t++) {
                var group=groups[t/2+(t%2)*6];
                trace.input[t]=group;
                for (var e:group) ByteBuffer.wrap(e.raw()).putLong(offsets[e.slot()],261+t);
            }
        }
        return trace;
    }

    static void measure(Path root,Path out,Trace38 trace,int scenario,int arm,int w) throws Exception {
        Path dir=Files.createTempDirectory(root,"trial");
        Path target=Files.copy(trace.original,dir.resolve("r.6.6.mca"));
        Path log=dir.resolve("log");
        var rows=new long[12][11];
        var gc=new Sync32.Sample();
        Sync32.counters(gc,-1);
        int lo=Region36.stamp();
        long anchor,closed,decoded,c0=cpu(),a0=alloc(),setup=now();
        var pool=new Spec39(arm,Spec39.LIMIT,Replay37.Anvil::pack);
        Wal37.Recovery restored;
        byte[] journal;
        int[] versions=new int[1024];
        List<Wal37.Edit> selected;
        long heap=0;
        try (pool) {
            try (var file=FileChannel.open(log,CREATE_NEW,WRITE)) {
                var state=new Wal37.State(Files.readAllBytes(trace.original));
                anchor=now();
                for (int t=0;t<12;t++) {
                    var group=trace.input[t];
                    long due=anchor+t*Sync32.PERIOD;
                    long wait=cpu(),before=now();
                    Release34.await(due);
                    long start=now(),c=cpu(),a=alloc();
                    var frame=Wal37.encode(state,group,true);
                    long encoded=now();
                    var buf=ByteBuffer.wrap(frame.bytes());
                    while (buf.hasRemaining()) Wal37.require(file.write(buf)>0,"no write progress");
                    file.force(true);
                    state.apply(group,frame.digest());
                    long forced=now();
                    int backlog=pool.commit(t+1,group,state.latest);
                    long ack=now();
                    long[] m=rows[t];
                    m[0]=due; m[1]=before; m[2]=start; m[3]=encoded; m[4]=forced; m[5]=ack;
                    m[6]=cpu()-c; m[7]=alloc()-a; m[8]=c-wait; m[9]=backlog; m[10]=frame.bytes().length;
                    heap=Math.max(heap,Duet33.heap());
                }
            }
            pool.seal();
            closed=now();
            journal=Files.readAllBytes(log);
            restored=Wal37.recover(Files.readAllBytes(trace.original),journal,12);
            Wal37.require(restored.groups().size()==12 && restored.consumed()==journal.length,"incomplete WAL");
            selected=Fold38.select(restored.groups(),0,12,true);
            for (int t=0;t<12;t++) for (var e:restored.groups().get(t)) versions[e.slot()]=t+1;
            decoded=now();
        }
        long joined=now(),opened,bytes=0;
        try (var store=new Replay37.Anvil(target)) {
            opened=now();
            for (var e:selected) {
                var b=pool.take(e,versions[e.slot()]);
                if (b==null) b=Replay37.Anvil.pack(e.raw());
                bytes+=b.remaining()+8192;
                store.put(e.slot(),b);
            }
        }
        long end=now(),cost=cpu()-c0,allocated=alloc()-a0;
        heap=Math.max(heap,Math.max(Duet33.heap(),pool.workerHeap));
        Sync32.counters(gc,1);
        int hi=Region36.stamp();
        Wal37.require(pool.entries==0 && pool.retained==0 && selected.size()==trace.distinct,"not drained");
        trace.checkFrames(restored,12);
        trace.checkRegion(Files.readAllBytes(target),12,lo,hi);
        if (w>=0 && arm==0) Files.write(out.resolve(scenario+".wal"),journal,CREATE_NEW);
        var sha=HexFormat.of().formatHex(Wal37.hash(journal,0,journal.length));
        Files.delete(log);
        Files.delete(target);
        Files.delete(dir);
        windows.append(w+","+scenario+","+arm+","+setup+","+anchor+","+closed+","+decoded+","+joined+","+
                       opened+","+end+","+cost+","+allocated+","+pool.workerCpu+","+pool.workerAlloc+","+heap+","+
                       gc.gcCount+","+gc.gcMs+","+pool.highJobs+","+pool.highEntries+","+pool.highBytes+","+
                       selected.size()+","+bytes+","+sha+"\n");
        for (int t=0;t<12;t++) {
            ticks.append(w+","+t);
            for (long v:rows[t]) ticks.append(',').append(v);
            ticks.append('\n');
        }
        for (var job:pool.events) {
            Wal37.require(job.outcome>0 && job.input==null && job.packed==null,"job leak");
            jobs.append(w+","+job.slot+","+job.version+","+job.offered+","+job.begin+","+job.end+","+job.outcome+"\n");
        }
    }

    public static void main(String[] args) throws Exception {
        Path root=Path.of(args[0]),fixture=Path.of(args[1]),out=Path.of(args[2]);
        int fork=Integer.parseInt(args[3]);
        if (!Sync32.THREADS.isThreadCpuTimeEnabled() || !Sync32.THREADS.isThreadAllocatedMemoryEnabled())
            throw new AssertionError("missing counters");
        int w=-4;
        for (String block:args[4].split(",")) {
            int scenario=block.charAt(0)-'0';
            var trace=input(fixture,fork,scenario);
            for (char c:block.substring(2).toCharArray()) measure(root,out,trace,scenario,c-'0',w++);
        }
        for (int scenario=0;scenario<4;scenario++)
            input(fixture,fork,scenario).checkPrefixes(out.resolve(scenario+".wal"));
        Files.writeString(out.resolve("windows.csv"),windows,CREATE_NEW);
        Files.writeString(out.resolve("ticks.csv"),ticks,CREATE_NEW);
        Files.writeString(out.resolve("jobs.csv"),jobs,CREATE_NEW);
        System.out.println("SCHEDULE_OK "+w+" 48 "+Files.getFileStore(root).type()+" "+Sync32.VM.maxMemory());
    }
}
