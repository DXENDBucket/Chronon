package research.deadlines;

import java.io.*;
import java.nio.file.*;
import java.util.*;
import java.util.zip.*;

/** Differential check, including failures while unwinding nested try-with-resources. */
public final class StreamCheck {
    static final class Target extends OutputStream {
        final List<String> calls=new ArrayList<>();
        final ByteArrayOutputStream bytes=new ByteArrayOutputStream();
        final Map<Integer,IOException> failures=new HashMap<>();

        Target(int... at) {
            for (int n:at) failures.put(n,new IOException("injected "+n));
        }
        void step(String op) throws IOException {
            calls.add(op);
            IOException ex=failures.get(calls.size());
            if (ex!=null) throw ex;
        }
        @Override public void write(int b) throws IOException { step("int"); bytes.write(b); }
        @Override public void write(byte[] b) throws IOException { step("array"); bytes.write(b); }
        @Override public void write(byte[] b,int off,int n) throws IOException {
            step("range "+off+" "+n); bytes.write(b,off,n);
        }
        @Override public void flush() throws IOException { step("flush"); }
        @Override public void close() throws IOException { step("close"); }
    }

    static void gzip(OutputStream out,byte[] raw) throws IOException {
        try (out; var buffer=new BufferedOutputStream(out)) {
            try (var data=new DataOutputStream(new BufferedOutputStream(new GZIPOutputStream(buffer)))) {
                data.write(raw);
            }
        }
    }

    static String error(IOException ex,Target t) {
        if (!t.failures.containsValue(ex)) throw new AssertionError("new exception",ex);
        StringJoiner nested=new StringJoiner(",",ex.getMessage()+"[","]");
        for (Throwable child:ex.getSuppressed()) nested.add(error((IOException)child,t));
        return nested.toString();
    }

    static String attempt(Target sink,OutputStream out,byte[] raw) {
        try {
            gzip(out,raw);
            return "ok";
        } catch (IOException ex) { return error(ex,sink); }
    }

    static void compare(byte[] raw,byte[] expected,int... faults) {
        var original=new Target(faults);
        var observed=new Target(faults);
        var capture=new TimedStream.Capture();
        String a=attempt(original,original,raw);
        String b=attempt(observed,new TimedStream(observed,capture),raw);
        if (!a.equals(b) || !original.calls.equals(observed.calls) ||
            !Arrays.equals(original.bytes.toByteArray(),observed.bytes.toByteArray()) ||
            (faults.length>0)==a.equals("ok"))
            throw new AssertionError(a+" "+b+" "+original.calls+" "+observed.calls);
        if (faults.length==0 && (capture.overflow || capture.calls!=3443455 ||
            !Arrays.equals(expected,observed.bytes.toByteArray()) ||
            !Arrays.equals(expected,Arrays.copyOf(capture.copy,capture.bytes))))
            throw new AssertionError("mismatch "+original.calls);
    }

    public static void main(String[] args) throws IOException {
        try (var zip=new ZipFile(args[0])) {
            byte[] file=zip.getInputStream(zip.getEntry("world/level.dat")).readAllBytes();
            byte[] raw=new GZIPInputStream(new ByteArrayInputStream(file)).readAllBytes();
            compare(raw,file);
            for (int n=1;n<=7;n++) compare(raw,file,n);
            compare(raw,file,1,2,3,4,5,6,7,8,9);
            compare(raw,file,4,5,6,7);
        }
        var sink=new Target();
        var c=new TimedStream.Capture();
        OutputStream out=new TimedStream(sink,c);
        out.write(42);
        out.write(new byte[]{7});
        out.write(new byte[]{1,2,3},1,1);
        out.write(new byte[9000]);
        if (c.calls!=1232 || !c.overflow || sink.bytes.size()!=9003 ||
            !sink.calls.equals(List.of("int","array","range 1 1","array"))) throw new AssertionError();
        System.out.println("STREAM_OK snapshot, 7 single and 2 compound failures, overloads, overflow");
    }
}
