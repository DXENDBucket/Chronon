import java.util.Arrays;
import java.util.Random;

/** Exercise all 16 switch points, both directions and wraps at the leftmost lane. */
public final class ReplayTest {
    public static void main(String[] args) {
        var oracle=new Replay.Host(Replay.Plan.S);
        var sums=new Replay.Host(Replay.Plan.I);
        var folds=new Replay.Host(Replay.Plan.F);
        var plans=new Replay.Host[]{oracle,sums,folds};
        var row=new Replay.Row();
        var rng=new Random(187);
        for(int k=0;k<512;k++) {
            int i=k<128?0:k<256?Replay.N-1:rng.nextInt(Replay.N);
            int slot=i*Replay.M+(k<256?26:rng.nextInt(Replay.M));
            int count=oracle.outputs[slot];
            int delta=count==0?1:count==64?-1:k<256?(k%128<64?1:-1):(rng.nextBoolean()?1:-1);
            for (var host:plans) host.update(i,slot,delta,row);
            oracle.scan(row);
            Replay.require(Arrays.equals(oracle.totals,sums.totals));
            for(int threshold=1;threshold<=16;threshold++)
                Replay.require(oracle.observe(threshold)==folds.observe(threshold));
        }
        // Equal totals in two different slots must not license slot-sensitive substitutions.
        var a=new Replay.Host(Replay.Plan.F);
        var b=new Replay.Host(Replay.Plan.F);
        a.update(0,0,1,row);
        b.update(0,1,1,row);
        Replay.require(a.outputs[0]!=b.outputs[0]);
        for(int t=1;t<=16;t++) Replay.require(a.observe(t)==b.observe(t));
        System.out.println("512 mutations, 8192 threshold checks, slot-sensitive counterexample");
    }
}
