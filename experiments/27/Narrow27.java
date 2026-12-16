package research.deadlines;

import java.io.*;
import java.nio.file.*;
import java.util.*;
import java.security.*;
import net.minecraft.nbt.*;

public final class Narrow27 {
    private static final int SIZE=Save15.COUNT*Save15.WINDOWS;
    private static final TimedStream.Capture[] captures=new TimedStream.Capture[SIZE];
    private static final CompoundTag[] tags=new CompoundTag[SIZE];
    private static final int[] ticks=new int[SIZE];
    private static Thread server;
    private static int count;

    public static void init() {
        server=Thread.currentThread();
        for (int i=0;i<SIZE;i++) captures[i]=new TimedStream.Capture();
    }

    public static OutputStream wrap(OutputStream out,CompoundTag tag) {
        if (Thread.currentThread()!=server || !Save15.active) return out;
        var sample=Save15.current;
        // The unmodified experiment 25 clock brackets exactly the call from saveLevelData.
        if (sample==null || sample.row<0 || sample.levelStart==0 || sample.levelStop!=0) return out;
        if (count==SIZE) {
            count++;
            return out;
        }
        if (count>SIZE) return out;
        tags[count]=tag;
        ticks[count]=sample.tick;
        return new TimedStream(out,captures[count++]);
    }

    public static void after(int tick) throws IOException {
        if (tick!=Save15.FIRST+Save15.PERIOD*(Save15.WINDOWS-1)+Save15.LENGTH-1) return;
        if (count!=SIZE) throw new AssertionError("metadata count "+count);
        MessageDigest sha;
        try { sha=MessageDigest.getInstance("SHA-256"); }
        catch (NoSuchAlgorithmException e) { throw new AssertionError(e); }
        var lines=new StringBuilder("tick,calls,begin1,end1,bytes1,begin2,end2,bytes2,header,sha256\n");
        for (int i=0;i<count;i++) {
            var c=captures[i];
            if (c.overflow || c.writes!=2 || c.calls!=3443455 || c.lengths[0]!=10)
                throw new AssertionError("output shape "+ticks[i]+" "+c.calls);
            var reference=new ByteArrayOutputStream();
            NbtIo.writeCompressed(tags[i],reference);
            var bytes=Arrays.copyOf(c.copy,c.bytes);
            if (!Arrays.equals(reference.toByteArray(),bytes))
                throw new AssertionError("metadata mismatch at "+ticks[i]);
            if (i==count-1 && !Arrays.equals(bytes,Files.readAllBytes(Path.of("checkpoint/level.dat"))))
                throw new AssertionError("final metadata file");
            lines.append(ticks[i]).append(',').append(c.calls);
            for (int j=0;j<2;j++) lines.append(',').append(c.start[j]-Save15.origin)
                .append(',').append(c.end[j]-Save15.origin).append(',').append(c.lengths[j]);
            lines.append(',').append(HexFormat.of().formatHex(bytes,0,10)).append(',')
                .append(HexFormat.of().formatHex(sha.digest(bytes))).append('\n');
            tags[i]=null;
        }
        Files.writeString(Path.of("stream.csv"),lines);
        System.out.println("STREAM27_FINISHED");
    }
}
