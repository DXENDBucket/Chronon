package research.line;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

/** Same probe and clock calls in both arms. The plan selects the original MXBean calls. */
final class Switch91 {
    static final long[][] times=new long[12][8];
    static int index;

    static void reset() {
        var point=times[index];
        boolean sample=Bench49.phase.name().equals("read");
        point[3]=sample?1:0;
        long start=System.nanoTime();
        if (sample) Pressure59.reset();
        long end=System.nanoTime();
        point[4]=start-Bench49.epoch;
        point[5]=end-Bench49.epoch;
    }

    static void finish(int age,int size,int step) {
        var point=times[index++];
        boolean sample=point[3]==1;
        long start=System.nanoTime();
        if (sample) Pressure59.finish(age,size,step);
        long end=System.nanoTime();
        point[0]=age;
        point[1]=size;
        point[2]=step;
        point[6]=start-Bench49.epoch;
        point[7]=end-Bench49.epoch;
    }

    static void save() throws IOException {
        boolean sample=times[0][3]==1;
        if (index!=times.length) throw new AssertionError("missing windows");
        String[] original=sample ? Pressure59.log.toString().split("\n") : null;
        if (sample && original.length!=1+index) throw new AssertionError("missing samples");
        var out=new StringBuilder("tick,size,step,ns,cpu_ns,free_B,total_B,cpu_load_ppm,proc_load_ppm,"
                +"gc_count,gc_ms,enabled,begin_reset,end_reset,begin_finish,end_finish\n");
        for (int i=0;i<index;i++) {
            long[] p=times[i];
            if (sample) out.append(original[i+1]);
            else out.append(p[0]).append(',').append(p[1]).append(',').append(p[2]).append(',')
                    .append(p[6]-p[5]).append(",-1,-1,-1,-1,-1,-1,-1");
            for (int j=3;j<p.length;j++) out.append(',').append(p[j]);
            out.append('\n');
        }
        Files.writeString(Path.of("pressure.csv"),out);
    }
}
