package research.line;

import com.sun.management.OperatingSystemMXBean;
import java.io.IOException;
import java.lang.management.*;
import java.nio.file.*;
import java.util.*;

public final class Pressure59 {
    static final OperatingSystemMXBean system=(OperatingSystemMXBean)ManagementFactory.getOperatingSystemMXBean();
    static final List<GarbageCollectorMXBean> collectors=ManagementFactory.getGarbageCollectorMXBeans();
    static final StringBuilder log=new StringBuilder(
            "tick,size,step,ns,cpu_ns,free_B,total_B,cpu_load_ppm,proc_load_ppm,gc_count,gc_ms\n");
    static long stamp,cpu,count,time;
    static long gc(boolean duration) {
        long sum=0;
        for (var g:collectors) sum+=Math.max(0,duration?g.getCollectionTime():g.getCollectionCount());
        return sum;
    }
    static void reset() {
        system.getCpuLoad();
        system.getProcessCpuLoad();
        count=gc(false);
        time=gc(true);
        cpu=system.getProcessCpuTime();
        stamp=System.nanoTime();
    }
    static void finish(int age,int size,int step) {
        long stop=System.nanoTime(),used=system.getProcessCpuTime();
        long collections=gc(false),duration=gc(true);
        log.append(age);
        for (long n:new long[]{size,step,stop-stamp,used-cpu,system.getFreeMemorySize(),system.getTotalMemorySize(),
                Math.round(system.getCpuLoad()*1e6),Math.round(system.getProcessCpuLoad()*1e6),
                collections-count,duration-time}) log.append(',').append(n);
        log.append('\n');
    }
    static void save() throws IOException { Files.writeString(Path.of("pressure.csv"),log); }
}
