package example;

import chronon.host.TickModule;
import chronon.host.World;

/** Eight original press lanes, backed by native barrel slot zero. */
public final class LineModule implements TickModule {
    private static final String KEY="chronon:line";
    private static final long LOW=0x11111111L;
    private boolean armed,cancel;
    private long work,last;
    private int step;

    public void install(World w) {
        w.command("chronon_arm",()->{
            if (armed) throw new IllegalStateException("already armed");
            work=w.read(KEY);
            if (work<0 || work>0xffffffffL) throw new IllegalArgumentException("phase range");
            for (int i=0;i<8;i++) if ((work>>>(4*i)&15)>8) throw new IllegalArgumentException("phase");
            last=w.time();
            armed=true;
            System.out.println("LINE armed="+work);
        });
        w.command("chronon_cancel",()->{
            if (!armed) throw new IllegalStateException("not armed");
            cancel=true;
            System.out.println("LINE cancel=1");
        });
    }

    public static long advance(long work,long occupied,long enabled) {
        // One bit per nibble in the masks. Clear absent lanes, saturate all others at 8.
        work&=occupied*15;
        return work+(enabled&occupied&LOW&~(work>>>3));
    }

    public void endTick(World w,long time) {
        if (!armed || last==time) return;
        if (time!=last+1) throw new IllegalStateException("time gap");
        last=time;
        long occupied=0,power=0;
        for (int i=0;i<8;i++) {
            int x=2+3*(i%4),z=2+3*(i/4);
            int input=w.input(x,5,z),output=w.output(x,4,z);
            if (input<0 || output<0) throw new IllegalStateException("missing or changed barrel");
            if (input>0) occupied|=1L<<(4*i);
            if (w.powered(x,5,z)) power|=1L<<(4*i);
        }
        work=advance(work,occupied,power);
        long due=(work>>>3)&power&LOW;
        int made=0,canceled=0;
        for (;due!=0;due&=due-1) {
            int shift=Long.numberOfTrailingZeros(due),i=shift/4;
            if (i==0 && cancel) {
                canceled=1;
                cancel=false;
                continue;
            }
            if (w.press(2+3*(i%4),5,2+3*(i/4))) {
                work&=~(15L<<shift);
                made|=1<<i;
            }
        }
        if (w.read(KEY)!=work) w.store(KEY,work);
        System.out.println("LINE tick="+(++step)+" time="+time+" occupied="+occupied+
            " power="+power+" work="+work+" canceled="+canceled+" made="+made);
    }
}
