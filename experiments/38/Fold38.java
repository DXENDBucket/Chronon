import java.io.*;
import java.nio.*;
import java.nio.channels.FileChannel;
import java.nio.file.*;
import java.util.*;
import static java.nio.file.StandardOpenOption.*;

/** Direct RegionFile, WAL replay all, WAL replay latest, WAL latest with a mid-window reader. */
final class Fold38 {
    static final StringBuilder ticks=new StringBuilder(
        "window,tick,due,wait_begin,start,encoded,ack,cpu,alloc,wait_cpu,bytes,heap\n");
    static final StringBuilder windows=new StringBuilder(
        "window,distinct,arm,key,raw,setup,anchor,done,closed,end,cpu,alloc,heap,gc_count,gc_ms,sha256\n");
    static final StringBuilder stages=new StringBuilder(
        "window,from,to,begin,decoded,selected,exported,read,writes,bytes,index_alloc,heap\n");
    static long now() { return Sync32.now(); }
    static long cpu() { return Release34.cpu(); }
    static long alloc() { return Release34.alloc(); }

    // Select by last occurrence, preserve that order. No lookahead across a visibility boundary.
    static List<Wal37.Edit> select(List<Wal37.Edit[]> groups,int from,int to,boolean fold) {
        var chosen=new ArrayList<Wal37.Edit>();
        BitSet seen=fold?new BitSet(1024):null;
        for (int t=to-1;t>=from;t--) {
            var group=groups.get(t);
            for (int i=group.length-1;i>=0;i--) {
                var e=group[i];
                if (fold && seen.get(e.slot())) continue;
                chosen.add(e);
                if (fold) seen.set(e.slot());
            }
        }
        Collections.reverse(chosen);
        return chosen;
    }

    static final class Stage {
        long begin,decoded,selected,exported,read,bytes,indexAlloc,heap;
        int from,to,writes;
        byte[] snapshot;
        void save(Path original,Path log,Path target,int lo,int hi,boolean fold) throws IOException {
            from=lo;
            to=hi;
            begin=now();
            var raw=Files.readAllBytes(log);
            var r=Wal37.recover(Files.readAllBytes(original),raw,to);
            Wal37.require(r.consumed()==raw.length && r.groups().size()==to,"missing frame");
            decoded=now();
            long a=alloc();
            var output=select(r.groups(),from,to,fold);
            indexAlloc=alloc()-a;
            selected=now();
            try (var store=new Replay37.Anvil(target)) {
                for (var e:output) {
                    var b=Replay37.Anvil.pack(e.raw());
                    bytes+=b.remaining()+8192;
                    store.put(e.slot(),b);
                    writes++;
                }
            }
            exported=now();
            if (hi==6) snapshot=Files.readAllBytes(target);
            read=now();
            heap=Duet33.heap();
        }
        void record(int w) {
            if (to!=0) stages.append(w+","+from+","+to+","+begin+","+decoded+","+selected+","+exported+","+
                                    read+","+writes+","+bytes+","+indexAlloc+","+heap+"\n");
        }
    }

    static void measure(Path root,Path out,Trace38 trace,int w,int arm) throws Exception {
        Path dir=Files.createTempDirectory(root,"trial");
        Path target=Files.copy(trace.original,dir.resolve("r.6.6.mca"));
        Path log=dir.resolve("log");
        boolean direct=arm==0;
        var mid=new Stage();
        var last=new Stage();
        var rows=new long[12][10];
        var gc=new Sync32.Sample();
        Sync32.counters(gc,-1);
        int lo=Region36.stamp();
        long anchor,done,c0=cpu(),a0=alloc(),setup=now();
        try (var store=direct?new Replay37.Anvil(target):null;
             var file=direct?null:FileChannel.open(log,CREATE_NEW,WRITE)) {
            var s=direct?null:new Wal37.State(Files.readAllBytes(trace.original));
            anchor=now();
            for (int t=0;t<12;t++) {
                var group=trace.input[t];
                long due=anchor+t*Sync32.PERIOD;
                long wait=cpu(),before=now();
                Release34.await(due);
                long start=now(),c=cpu(),a=alloc(),encoded,bytes=0;
                if (direct) {
                    var packed=new ByteBuffer[40];
                    for (int i=0;i<40;i++) {
                        packed[i]=Replay37.Anvil.pack(group[i].raw());
                        bytes+=packed[i].remaining()+8192;
                    }
                    encoded=now();
                    for (int i=0;i<40;i++) store.put(group[i].slot(),packed[i]);
                } else {
                    var frame=Wal37.encode(s,group,true);
                    encoded=now();
                    var buf=ByteBuffer.wrap(frame.bytes());
                    bytes=buf.remaining();
                    while (buf.hasRemaining()) Wal37.require(file.write(buf)>0,"no write progress");
                    file.force(true);
                    s.apply(group,frame.digest());
                }
                long ack=now();
                long[] m=rows[t];
                m[0]=due; m[1]=before; m[2]=start; m[3]=encoded; m[4]=ack; m[5]=cpu()-c;
                m[6]=alloc()-a; m[7]=c-wait; m[8]=bytes; m[9]=Duet33.heap();
                if (arm==3 && t==5) mid.save(trace.original,log,target,0,6,true);
            }
            done=now();
        }
        long closed=now();
        if (!direct) last.save(trace.original,log,target,mid.to,12,arm!=1);
        long end=now(),cost=cpu()-c0,allocated=alloc()-a0,heap=Duet33.heap();
        Sync32.counters(gc,1);
        int hi=Region36.stamp();
        if (mid.to!=0) trace.checkRegion(mid.snapshot,6,lo,hi);
        trace.checkRegion(Files.readAllBytes(target),12,lo,hi);
        String sha="-";
        if (!direct) {
            var bytes=Files.readAllBytes(log);
            sha=HexFormat.of().formatHex(Wal37.hash(bytes,0,bytes.length));
            if (w>=0 && arm==2) Files.write(out.resolve(trace.distinct+".wal"),bytes,CREATE_NEW);
            Files.delete(log);
        }
        Files.delete(target);
        Files.delete(dir);
        mid.record(w);
        last.record(w);
        windows.append(w+","+trace.distinct+","+arm+","+trace.key+","+trace.rawBytes+","+setup+","+anchor+","+
                       done+","+closed+","+end+","+cost+","+allocated+","+heap+","+gc.gcCount+","+gc.gcMs+","+sha+"\n");
        for (int t=0;t<12;t++) {
            ticks.append(w+","+t);
            for (long n:rows[t]) ticks.append(',').append(n);
            ticks.append('\n');
        }
    }

    public static void main(String[] args) throws Exception {
        Path root=Path.of(args[0]),fixture=Path.of(args[1]),out=Path.of(args[2]);
        int fork=Integer.parseInt(args[3]);
        if (!Sync32.THREADS.isThreadCpuTimeEnabled() || !Sync32.THREADS.isThreadAllocatedMemoryEnabled())
            throw new AssertionError("missing counters");
        int w=-4;
        var cases=new ArrayList<Trace38>();
        for (String step:args[4].split(",")) {
            var parts=step.split("-");
            var trace=new Trace38(fixture,fork,Integer.parseInt(parts[0]));
            if (w>=0) cases.add(trace);
            for (char c:parts[1].toCharArray()) measure(root,out,trace,w++,c-'0');
        }
        for (var trace:cases) trace.checkPrefixes(out.resolve(trace.distinct+".wal"));
        Files.writeString(out.resolve("windows.csv"),windows,CREATE_NEW);
        Files.writeString(out.resolve("ticks.csv"),ticks,CREATE_NEW);
        Files.writeString(out.resolve("stages.csv"),stages,CREATE_NEW);
        System.out.println("FOLD_OK "+w+" "+cases.size()*12+" "+Files.getFileStore(root).type()+" "+Sync32.VM.maxMemory());
    }
}
