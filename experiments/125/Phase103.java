package research.line;

import static research.line.Bench49.*;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.entity.BlockEntity;

/** A closed group owns one interval (origin, through). Objects retain their pre-interval fields. */
public final class Phase103 {
    static final int WIDTH=512;
    static int bulk,start,expanded,shared,next;
    static boolean blocked,internal,audit;
    private static long[] origin,through;
    private static boolean[] valid;
    private static int live;

    public interface Press { void chronon$work(int progress); }
    public interface Raw {
        int chronon$stale();
    }

    public static int value(BlockEntity be) {
        if (live==0) return -1;
        var p=be.getBlockPos();
        int i=p.getX()/2+16*p.getZ()+1024*((p.getY()-5)/5);
        if (i<0 || i>=valid.length*WIDTH || !valid[i/WIDTH]
                || (be!=machines[i] && be!=hoppers[i])) return -1;
        return (int)(through[i/WIDTH]-origin[i/WIDTH]);
    }

    public static long time(BlockEntity be,long raw) {
        int work=value(be);
        return work<0 ? raw : raw+work;
    }

    public static int cool(BlockEntity be,int raw) {
        int work=value(be);
        return work<0 ? raw : 8-work;
    }

    static void attach(int n) {
        if (n%WIDTH!=0 || live!=0) throw new AssertionError("layout");
        valid=new boolean[n/WIDTH];
        origin=new long[valid.length];
        through=new long[valid.length];
        blocked=false;
    }

    public static void escape() {
        if (internal || audit) return;
        blocked=true;
        release();
    }

    public static void release() {
        if (live==0) return;
        for (int g=0;g<valid.length;g++) if (valid[g]) expand(g);
    }

    private static void expand(int g) {
        int work=(int)(through[g]-origin[g]);
        valid[g]=false;
        live--;
        if (work==0) return;
        for (int i=g*WIDTH;i<(g+1)*WIDTH;i++) {
            ((Press)(Object)machines[i]).chronon$work(work);
            ((Pipe100)(Object)hoppers[i]).chronon$step(through[g],8-work);
        }
        expanded+=WIDTH;
    }

    static void admit(int last) {
        if (blocked || Delta100.hits-start!=WIDTH) return;
        int g=last/WIDTH;
        if (valid[g]) throw new AssertionError("duplicate");
        origin[g]=through[g]=machines[last].getLevel().getGameTime();
        valid[g]=true;
        live++;
    }

    static boolean advance(Level w,int first) {
        start=Delta100.hits;
        int g=first/WIDTH;
        if (!valid[g]) return false;
        long t=w.getGameTime();
        if (t!=through[g]+1 || t-origin[g]>=8) {
            expand(g);
            return false;
        }
        // Preserve the original group order even if an earlier callback observes this group.
        through[g]=t;
        for (int z=0;z<16;z+=8) for (int x=0;x<32;x+=8)
            Fuse97.mark(w,pos[first+32*z+x]);
        bulk++;
        shared+=WIDTH;
        return true;
    }
}
