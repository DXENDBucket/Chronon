package research.line;

import static research.line.Bench49.*;
import net.minecraft.world.level.Level;

/** One cursor for a closed synchronous cohort. Every original state field is current before return. */
public final class Phase103 {
    static int due,bulk;
    static boolean blocked,internal,audit;

    public interface Press { void chronon$work(int progress); }

    public static void escape() {
        if (internal || audit) return;
        blocked=true;
        due=0;
    }

    static void admit(int n) {
        // Every successful turn installed a fresh split, reset work, and set cooldown to eight.
        if (!blocked && Delta100.hits==n) due=1;
    }

    static boolean advance(Level w,int n) {
        blocked=false;
        int value=due;
        if (value==0) return false;
        if (n<1024 || n%1024!=0) throw new AssertionError("partial layer");
        long time=w.getGameTime();
        // This interval contains no callbacks. Each chunk's flag becomes visible in this turn.
        for (int z=0;z<32;z+=8) for (int x=0;x<32;x+=8)
            Fuse97.mark(w,pos[32*z+x]);
        for (int i=0;i<n;i++) {
            ((Press)(Object)machines[i]).chronon$work(value);
            ((Pipe100)(Object)hoppers[i]).chronon$step(time,8-value);
        }
        bulk=value;
        due=value==7?0:value+1;
        return true;
    }
}
