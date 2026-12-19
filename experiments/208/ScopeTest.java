import chronon.fuse.Invalidation;
import chronon.fuse.Plan;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.Random;

/** Contract and negative cases. No test timings are used by the benchmark. */
public final class ScopeTest implements Invalidation.Host {
    final Plan p;
    final Invalidation inv;
    final int[] values=new int[8192];
    Invalidation.Handle prior;
    boolean poison,fail;
    int transfers;

    ScopeTest(Path dir,String mode) {
        p=Plan.load(dir,"D");
        inv=new Invalidation(p,this,mode);
        Arrays.fill(values,4);
        inspect();
    }
    public int fresh(int i) { return values[i]; }
    public int total(int i) { return inv.remember(i,fresh(i)); }
    public void invalidateAll() {}
    public void transfer(int from,int to) {
        values[from]--;
        values[to]++;
        transfers++;
        if (fail) throw new IllegalStateException("failed after mutation");
        if (poison) { values[6000]--; values[6001]++; }
    }
    static void rejected(Runnable action) {
        try { action.run(); }
        catch (IllegalStateException expected) { return; }
        throw new AssertionError("accepted unsafe action");
    }
    public void relay(boolean undo) {
        inv.run(h->{
            rejected(()->p.inspect(1,false,this));
            rejected(()->inv.run(x->{}));
            if (prior!=null) rejected(()->prior.transfer(1,2));
            prior=h;
            h.transfer(undo?1:0,undo?0:1);
        });
    }
    long inspect() { p.inspect(1,false,this); return p.answer; }
    long oracle(int threshold) {
        long digest=0;
        for (int n:values) digest=digest*31+2*n+(n>=threshold?1:0);
        return digest;
    }

    void test() {
        p.inspect(64,false,this);
        Owner.require(p.result(1)!=p.result(17) && p.result(17)==oracle(2) && transfers==2);
        rejected(()->prior.transfer(0,1));
        rejected(()->inv.run(h->h.transfer(0,8192)));
        Owner.require(inspect()==oracle(1));
        fail=true;
        rejected(()->inv.run(h->rejected(()->h.transfer(10,11))));
        Owner.require(transfers==3 && inspect()==oracle(1) && p.refreshes==1);
        fail=false;
        var rng=new Random(208);
        for (int j=0;j<64;j++) {
            int target=2+rng.nextInt(8189);
            inv.run(h->{
                h.transfer(target,target+1);
                h.transfer(target,target+1);
            });
            Owner.require(inspect()==oracle(1));
            inv.run(h->{
                h.transfer(target+1,target);
                h.transfer(target+1,target);
            });
            Owner.require(inspect()==oracle(1));
        }
    }
    public static void main(String[] args) {
        int stale=0;
        Path path=Path.of(args[0]);
        for (String mode:new String[]{"F","P","W","D"}) {
            var q=new ScopeTest(path,mode);
            q.test();
            q.poison=true;
            q.inv.run(h->h.transfer(0,1));
            boolean wrong=q.inspect()!=q.oracle(1);
            Owner.require(wrong==!mode.equals("F"));
            if (wrong) stale++;
            q.p.revoke();
            Owner.require(q.inspect()==q.oracle(1));
        }
        Owner.require(stale==3);
        System.out.println("modes=4 repeated=512 swallowedFailures=4 hiddenHostWritesStale=PWD");
    }
}
