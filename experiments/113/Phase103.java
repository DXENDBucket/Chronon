package research.line;

import static research.line.Bench49.*;
import net.minecraft.world.level.Level;

/** 512 consecutive stations = 16 rows by 32. No callback can occur inside a quiet group. */
public final class Phase103 {
    static final int WIDTH=512;
    static final byte[] phases=new byte[N/WIDTH];
    static int bulk,start;
    static boolean blocked,internal,audit;

    public interface Press { void chronon$work(int progress); }

    public static void escape() {
        if (internal || audit || blocked) return;
        blocked=true;
        java.util.Arrays.fill(phases,(byte)0);
    }

    static void attach(int n) {
        if (n%WIDTH!=0 || n>N) throw new AssertionError("layout");
        java.util.Arrays.fill(phases,(byte)0);
    }

    static void admit(int last) {
        if (!blocked && Delta100.hits-start==WIDTH) phases[last/WIDTH]=1;
    }

    static boolean advance(Level w,int first) {
        start=Delta100.hits;
        int group=first/WIDTH;
        int value=phases[group];
        if (value==0) return false;
        long time=w.getGameTime();
        for (int z=0;z<16;z+=8) for (int x=0;x<32;x+=8)
            Fuse97.mark(w,pos[first+32*z+x]);
        for (int i=first;i<first+WIDTH;i++) {
            ((Press)(Object)machines[i]).chronon$work(value);
            ((Pipe100)(Object)hoppers[i]).chronon$step(time,8-value);
        }
        bulk++;
        phases[group]=(byte)(value==7?0:value+1);
        return true;
    }
}
