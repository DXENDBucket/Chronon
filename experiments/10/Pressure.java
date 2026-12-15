import dev.chronon.api.schedule.TickScheduler;
import java.util.Arrays;

/** Repeat a fixed half-active workload. Replay each path's timing against a 50 ms clock offline. */
public final class Pressure {
    static final int[] SIZES={500000,750000,1000000,1250000,1500000};

    static void run(int n, int fork) {
        int[] ids=Matrix.layout(n,1);
        Matrix.World[] worlds={new Matrix.World(n,null), new Matrix.World(n, TickScheduler.QueueMode.BUCKETS),
                new Matrix.World(n, TickScheduler.QueueMode.BITMAP)};
        for (var w:worlds) w.work=1;
        for (int s=-6;s<36;s++) {
            String order=Matrix.ORDERS[Math.floorMod(2*fork+s,6)];
            String prefix=s<0 ? null : fork+","+n+",5000,"+n/2+",1,1,CHANGE,"+s;
            Matrix.block(worlds,order,prefix,ids,n/2,Matrix.Phase.CHANGE,false,1);
        }
        for (var w:worlds) {
            if (!Arrays.equals(worlds[0].state,w.state) || !Arrays.equals(worlds[0].active,w.active))
                throw new AssertionError("state mismatch");
        }
        System.err.println("Checked "+n);
    }

    public static void main(String[] args) {
        int fork=Integer.parseInt(args[0]);
        Matrix.OUT.println("fork,n,bp,k,layout,work,phase,sample,idle,ticks,pos,path,ns,cpu,alloc,calls,hash");
        Matrix.run(4000,fork,true);
        for (int i=0;i<SIZES.length;i++) {
            System.gc(); // between independent sizes only
            run(SIZES[fork==0 ? i : fork==1 ? SIZES.length-1-i : (i*2+1)%SIZES.length],fork);
        }
        Matrix.OUT.flush();
        if (Matrix.OUT.checkError()) throw new AssertionError("output");
    }
}
