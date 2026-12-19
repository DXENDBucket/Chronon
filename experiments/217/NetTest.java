import chronon.fuse.Invalidation;
import chronon.fuse.Plan;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.Random;

/** Full scalar readings even if only the second threshold sees the temporary edit in the benchmark. */
public final class NetTest implements Invalidation.Host {
    final Plan plan;
    final Invalidation inv;
    final int[] counts=new int[8192];
    int amount=1;
    boolean hidden,inside;
    int moves;
    long middle;

    NetTest(Path dir,String mode) {
        Arrays.fill(counts,16);
        plan=Plan.load(dir,"D");
        inv=new Invalidation(plan,this,mode);
        inspect();
    }

    public void transfer(int from,int to) {
        counts[from]-=amount;
        counts[to]+=amount;
        if (hidden) { counts[2]--; counts[3]++; }
        moves++;
    }
    public int fresh(int i) { return counts[i]; }
    public int total(int i) { return inv.remember(i,counts[i]); }
    public void invalidateAll() {}
    public void relay(boolean undo) {
        if (inside) {
            inv.run(h->h.transfer(undo?1:0,undo?0:1));
            if (!undo) middle=oracle(2);
        }
    }
    long oracle(int t) {
        long h=0;
        for (int x:counts) h=h*31+2L*x+(x>=t?1:0);
        return h;
    }
    long inspect() {
        plan.inspect(1,false,this);
        return plan.answer;
    }
    void compare() {
        plan.inspect(16,false,this);
        for (int i=0;i<16;i++) Owner.require(plan.result(i)==oracle(i+1));
    }
    void ranges() {
        Random rng=new Random(217);
        for (int i=0;i<256;i++) {
            int lane=rng.nextInt(counts.length);
            int a=switch(i%8) {
                case 0 -> 0;
                case 1 -> 1728;
                case 2 -> 15;
                case 3 -> 17;
                default -> rng.nextInt(32);
            };
            counts[lane]=a;
            plan.replaced(lane,a);
            compare();
        }
        ScopeTest.rejected(()->plan.replaced(0,-1));
        ScopeTest.rejected(()->plan.replaced(0,1729));
        ScopeTest.rejected(()->plan.replaced(8192,0));
    }
    void periods() {
        inside=true;
        for (int fan:new int[]{1,3,49,50,51,97,98,99,1025,65536,1048576}) {
            plan.inspect(fan,false,this);
            long[] expected=new long[16];
            for (int i=0;i<16;i++) expected[i]=oracle(i+1);
            long h=0;
            for (int i=0;i<fan;i++) {
                long x=i==1?middle:expected[i%16];
                Owner.require(plan.result(i)==x);
                h=h*1_000_003+x+i;
            }
            Owner.require(plan.callbacks==fan && plan.answer==h);
        }
    }
    public static void main(String[] args) {
        Path path=Path.of(args[0]);
        new NetTest(path,"B").ranges();
        new NetTest(path,"B").periods();
        for (String mode:new String[]{"W","D","L","B"}) {
            ScopeTest old=new ScopeTest(path,mode);
            old.test();
            var n=new NetTest(path,mode);
            // Host still covers both addresses but a call changes two units instead of one.
            n.amount=2;
            n.inside=true;
            n.plan.inspect(32,false,n);
            Owner.require((n.plan.result(1)!=n.middle)==mode.equals("D"));
            Owner.require(n.plan.result(17)==n.oracle(2) && n.moves==2);
            // A hidden address is not repaired by any of these local strategies.
            n.inside=false;
            n.hidden=true;
            n.amount=1;
            n.inv.run(h->h.transfer(0,1));
            Owner.require(n.inspect()!=n.oracle(1));
            n.plan.revoke();
            n.compare();
        }
        System.out.println("ranges=256 thresholds=16 modes=WDLB staleAmount=D staleAddress=WDLB periods=11 copy="+
                           Boolean.getBoolean("copy217"));
    }
}
