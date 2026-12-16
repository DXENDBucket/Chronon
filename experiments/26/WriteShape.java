import java.io.*;
import java.util.*;
import java.util.zip.*;

/** Reproduce the file-facing calls of the nested JDK streams, with no disk writes or host. */
public class WriteShape {
    static class Sink extends ByteArrayOutputStream {
        final List<String> calls=new ArrayList<>();
        @Override public void write(byte[] data,int off,int n) {
            calls.add("write("+n+")");
            super.write(data,off,n);
        }
        @Override public void write(int b) { throw new AssertionError("single byte"); }
        @Override public void flush() { calls.add("flush"); }
        @Override public void close() { calls.add("close"); }
    }

    static void replay(byte[] raw,byte[] expected,int block) throws IOException {
        var sink=new Sink();
        // NbtIo.writeCompressed(Path), writeCompressed(OutputStream) and createCompressorStream.
        try (sink; var fileBuffer=new BufferedOutputStream(sink)) {
            var gzip=new GZIPOutputStream(fileBuffer);
            try (var data=new DataOutputStream(new BufferedOutputStream(gzip))) {
                for (int i=0;i<raw.length;i+=block)
                    data.write(raw,i,Math.min(block,raw.length-i));
                if (sink.size()!=0) throw new AssertionError("premature file call");
            }
        }
        if (!Arrays.equals(expected,sink.toByteArray())) throw new AssertionError("changed gzip bytes");
        if (!sink.calls.subList(0,2).equals(List.of("write(10)","flush")) ||
            sink.calls.stream().filter(c->c.startsWith("write(")).count()!=2)
            throw new AssertionError(sink.calls);
        System.out.println("block="+block+" "+sink.calls);
    }

    public static void main(String[] args) throws IOException {
        try (var zip=new ZipFile(args[0])) {
            byte[] file=zip.getInputStream(zip.getEntry("world/level.dat")).readAllBytes();
            byte[] raw=new GZIPInputStream(new ByteArrayInputStream(file)).readAllBytes();
            System.out.println("raw="+raw.length+" compressed="+file.length+
                    " first10="+HexFormat.of().formatHex(file,0,10));
            replay(raw,file,raw.length);
            replay(raw,file,1);
        }
    }
}
