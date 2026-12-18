package research.line;

import java.util.concurrent.atomic.AtomicLongArray;
import static research.line.Bench49.*;

/** Completion callbacks only timestamp a private slot. Never poll or wait for a write in the probe. */
public final class Barrier159 {
    private static final long[] began=new long[4096];
    private static final AtomicLongArray ended=new AtomicLongArray(began.length);
    static long entry,elapsed,saveCpu,submit,oldest,latest;
    static int entered,left,completions;
    private static int at;
    static void reset() {
        entry=elapsed=saveCpu=submit=oldest=latest=0;
        entered=left=completions=at=0;
    }
    public static long issue() {
        return Writes107.world==null?0:System.nanoTime();
    }
    public static void submitted(long stamp) {
        if (stamp==0) return;
        began[Writes107.issued]=stamp;
        if (active) submit+=System.nanoTime()-stamp;
    }
    static void done(int id) { ended.set(id,System.nanoTime()); }
    public static void before() {
        if (!active) return;
        check(entry==0,"nested or repeated save");
        entry=System.nanoTime();
        saveCpu=bean.getCurrentThreadCpuTime();
        at=Writes107.issued;
        for (int i=0;i<at;i++) {
            long t=ended.get(i);
            if (t==0 || t>=entry) {
                entered++;
                oldest=Math.max(oldest,entry-began[i]);
            }
        }
    }
    public static void after() {
        if (!active) return;
        long exit=System.nanoTime();
        elapsed=exit-entry;
        saveCpu=bean.getCurrentThreadCpuTime()-saveCpu;
        for (int i=0;i<Writes107.issued;i++) {
            long t=ended.get(i);
            if (t==0 || t>exit) left++;
            else if (t>=entry) {
                completions++;
                latest=Math.max(latest,t-entry);
            }
        }
    }
}
