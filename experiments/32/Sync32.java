import java.io.*;
import java.lang.management.*;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.locks.LockSupport;
import java.util.zip.*;
import static java.nio.file.StandardOpenOption.*;

/** Standalone, disposable temporary files only. No publication or game callbacks. */
public final class Sync32 {
    static final int HEADER=10, CAPACITY=8192;
    static final long PERIOD=50_000_000L;
    static final OpenOption[] OPTIONS={SYNC,WRITE,CREATE,TRUNCATE_EXISTING};
    static final com.sun.management.ThreadMXBean THREADS=
            (com.sun.management.ThreadMXBean)ManagementFactory.getThreadMXBean();
    static final GarbageCollectorMXBean[] GC=ManagementFactory.getGarbageCollectorMXBeans()
            .toArray(GarbageCollectorMXBean[]::new);
    static final Runtime VM=Runtime.getRuntime();
    static final long ORIGIN=System.nanoTime();

    record Input(byte[] packed,byte[] raw) {
        static Input load(String zipPath) throws IOException {
            try (var archive=new ZipFile(zipPath)) {
                byte[] packed=archive.getInputStream(archive.getEntry("world/level.dat")).readAllBytes();
                try (var gzip=new GZIPInputStream(new ByteArrayInputStream(packed))) {
                    return new Input(packed,gzip.readAllBytes());
                }
            }
        }
    }

    // A private frame, never exposed as a forwarding or host flush wrapper.
    static final class Frame extends OutputStream {
        final byte[] data=new byte[CAPACITY];
        int used;
        @Override public void write(int value) throws IOException {
            if (used==data.length) throw new IOException("frame full");
            data[used++]=(byte)value;
        }
        @Override public void write(byte[] b,int off,int n) throws IOException {
            Objects.checkFromIndexSize(off,n,b.length);
            if (n>data.length-used) throw new IOException("frame full");
            System.arraycopy(b,off,data,used,n);
            used+=n;
        }
    }

    static void gzip(OutputStream destination,byte[] raw) throws IOException {
        try (var data=new DataOutputStream(new BufferedOutputStream(new GZIPOutputStream(destination)))) {
            data.write(raw);
        }
    }

    // Own and close the file in every path. The nested stream in case 2
    // also closes its destination, just as in NbtIo.writeCompressed(Path).
    static void emit(OutputStream file,Input input,int mode) throws IOException {
        try (file) {
            switch (mode) {
                case 0 -> {
                    file.write(input.packed,0,HEADER);
                    file.write(input.packed,HEADER,input.packed.length-HEADER);
                }
                case 1 -> file.write(input.packed,0,input.packed.length);
                case 2 -> {
                    try (var buffer=new BufferedOutputStream(file)) {
                        gzip(buffer,input.raw);
                    }
                }
                case 3 -> {
                    var frame=new Frame();
                    gzip(frame,input.raw);
                    file.write(frame.data,0,frame.used);
                }
                default -> throw new IllegalArgumentException("invalid mode");
            }
        }
    }

    static final class Sample {
        static final String COLUMNS="fork,phase,cadence,warmup,index,mode,due,begin,created,opened,"+
                "first_start,first_end,first_bytes,second_start,second_end,second_bytes,"+
                "closing,close_ns,end,writes,flushes,closes,cpu,alloc,heap,gc_count,gc_ms,checked,cleaned";
        int fork,phase,cadence,warmup,index,mode,firstBytes,secondBytes,writes,flushes,closes;
        long due,begin,created,opened,firstStart,firstEnd,secondStart,secondEnd,closing,closeNs,end;
        long cpu,alloc,heap,gcCount,gcMs,checked,cleaned;
        String csv() {
            return fork+","+phase+","+cadence+","+warmup+","+index+","+mode+","+due+","+begin+","+created+","+
                opened+","+firstStart+","+firstEnd+","+firstBytes+","+secondStart+","+secondEnd+","+secondBytes+","+
                closing+","+closeNs+","+end+","+writes+","+flushes+","+closes+","+cpu+","+alloc+","+heap+","+
                gcCount+","+gcMs+","+checked+","+cleaned;
        }
    }

    static final class Meter extends OutputStream {
        final OutputStream file;
        final Sample s;
        Meter(OutputStream file,Sample s) { this.file=file; this.s=s; }
        @Override public void write(int value) { throw new AssertionError("unexpected single byte"); }
        @Override public void write(byte[] b,int off,int n) throws IOException {
            long a=now();
            file.write(b,off,n);
            long z=now();
            if (++s.writes==1) {
                s.firstStart=a; s.firstEnd=z; s.firstBytes=n;
            } else if (s.writes==2) {
                s.secondStart=a; s.secondEnd=z; s.secondBytes=n;
            } else throw new AssertionError("unexpected write");
        }
        @Override public void flush() throws IOException {
            s.flushes++;
            file.flush();
        }
        @Override public void close() throws IOException {
            long a=now();
            file.close();
            long z=now();
            if (++s.closes==1) s.closing=a;
            s.closeNs+=z-a;
        }
    }

    static long now() { return System.nanoTime()-ORIGIN; }

    static void counters(Sample s,int sign) {
        for (var gc:GC) {
            s.gcCount+=sign*gc.getCollectionCount();
            s.gcMs+=sign*gc.getCollectionTime();
        }
    }

    static void trial(Path root,Input input,Sample s) throws IOException {
        if (s.due!=0) {
            long delay;
            while ((delay=s.due-now())>0) LockSupport.parkNanos(delay);
        }
        counters(s,-1);
        long alloc=THREADS.getCurrentThreadAllocatedBytes();
        long cpu=THREADS.getCurrentThreadCpuTime();
        s.begin=now();
        Path path=Files.createTempFile(root,"level",".dat");
        try {
            s.created=now();
            OutputStream file=Files.newOutputStream(path,OPTIONS);
            s.opened=now();
            emit(new Meter(file,s),input,s.mode);
            s.end=now();
            s.cpu=THREADS.getCurrentThreadCpuTime()-cpu;
            s.alloc=THREADS.getCurrentThreadAllocatedBytes()-alloc;
            s.heap=VM.totalMemory()-VM.freeMemory();
            counters(s,1);
            boolean split=s.mode%2==0;
            int n=input.packed.length;
            if (s.firstBytes!=(split?HEADER:n) || s.secondBytes!=(split?n-HEADER:0) ||
                s.writes!=(split?2:1) || s.closes!=(s.mode==2?2:1) || s.flushes!=(s.mode==2?3:0))
                throw new AssertionError("unexpected stream shape "+s.csv());
            if (!Arrays.equals(Files.readAllBytes(path),input.packed))
                throw new AssertionError("read-back mismatch "+s.csv());
            s.checked=now();
        } finally {
            Files.delete(path);
        }
        s.cleaned=now();
    }

    public static void main(String[] args) throws IOException {
        if (!THREADS.isThreadCpuTimeEnabled() || !THREADS.isThreadAllocatedMemoryEnabled())
            throw new AssertionError("missing counters");
        Input input=Input.load(args[0]);
        Path root=Path.of(args[1]);
        int fork=Integer.parseInt(args[2]);
        var rows=new ArrayList<Sample>();
        for (int phase=0;phase<2;phase++) {
            int cadence=(fork+phase)%2;
            String order=args[3+phase];
            for (int i=-64;i<order.length();i++) {
                var s=new Sample();
                s.fork=fork;
                s.phase=phase;
                s.cadence=cadence;
                s.index=i;
                s.warmup=i<0?1:0;
                s.mode=order.charAt(Math.floorMod(i,order.length()))-'0';
                rows.add(s);
            }
        }
        long start=0;
        for (var s:rows) {
            if (s.index==0) start=now();
            if (s.warmup==0 && s.cadence==1) s.due=start+s.index*PERIOD;
            trial(root,input,s);
        }
        var csv=new StringBuilder(Sample.COLUMNS).append('\n');
        for (var s:rows) csv.append(s.csv()).append('\n');
        Files.writeString(Path.of(args[5]),csv,CREATE_NEW,WRITE);
        System.out.println("SYNC32_OK "+rows.size()+" "+input.packed.length+" "+input.raw.length+
                " "+Files.getFileStore(root).type()+" "+VM.maxMemory());
    }
}
