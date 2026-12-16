package research.deadlines;

import java.io.*;
import java.nio.file.*;
import java.util.*;
import java.security.*;
import net.minecraft.nbt.*;

public final class Switch28 {
    private static final int SIZE=Save15.COUNT*Save15.WINDOWS;
    private static final String MASK=System.getProperty("chronon.mask","");
    private static final TimedStream.Capture[] captures=new TimedStream.Capture[SIZE];
    private static final CompoundTag[] tags=new CompoundTag[SIZE];
    private static final int[] ticks=new int[SIZE];
    private static Thread server;
    private static int count;

    public static void init() {
        if (MASK.length()!=SIZE || !MASK.matches("[01]+")) throw new IllegalArgumentException("observation schedule");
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
        int index=count++;
        // Keep the reference tag and outer clocks on both arms. Never wrap the control.
        return MASK.charAt(index)=='1' ? new TimedStream(out,captures[index]) : out;
    }

    public static void after(int tick) throws IOException {
        if (tick!=Save15.FIRST+Save15.PERIOD*(Save15.WINDOWS-1)+Save15.LENGTH-1) return;
        if (count!=SIZE) throw new AssertionError("metadata count "+count);
        MessageDigest sha;
        try { sha=MessageDigest.getInstance("SHA-256"); }
        catch (NoSuchAlgorithmException e) { throw new AssertionError(e); }
        var lines=new StringBuilder("tick,calls,begin1,end1,bytes1,begin2,end2,bytes2,header,sha256\n");
        var switches=new StringBuilder("tick,timed,bytes,sha256\n");
        for (int i=0;i<count;i++) {
            var c=captures[i];
            var reference=new ByteArrayOutputStream();
            NbtIo.writeCompressed(tags[i],reference);
            tags[i]=null;
            var bytes=reference.toByteArray();
            String digest=HexFormat.of().formatHex(sha.digest(bytes));
            switches.append(ticks[i]).append(',').append(MASK.charAt(i)).append(',')
                .append(bytes.length).append(',').append(digest).append('\n');
            if (i==count-1 && !Arrays.equals(bytes,Files.readAllBytes(Path.of("checkpoint/level.dat"))))
                throw new AssertionError("final metadata file");
            if (MASK.charAt(i)=='0') {
                if (c.calls!=0 || c.writes!=0 || c.overflow) throw new AssertionError("control wrapped");
                continue;
            }
            if (c.overflow || c.writes!=2 || c.calls!=3443455 || c.lengths[0]!=10)
                throw new AssertionError("output shape "+ticks[i]+" "+c.calls);
            if (!Arrays.equals(Arrays.copyOf(c.copy,c.bytes),bytes))
                throw new AssertionError("metadata mismatch at "+ticks[i]);
            lines.append(ticks[i]).append(',').append(c.calls);
            for (int j=0;j<2;j++) lines.append(',').append(c.start[j]-Save15.origin)
                .append(',').append(c.end[j]-Save15.origin).append(',').append(c.lengths[j]);
            lines.append(',').append(HexFormat.of().formatHex(bytes,0,10)).append(',')
                .append(digest).append('\n');
        }
        Files.writeString(Path.of("stream.csv"),lines);
        Files.writeString(Path.of("switch.csv"),switches);
        System.out.println("SWITCH28_FINISHED");
    }
}
