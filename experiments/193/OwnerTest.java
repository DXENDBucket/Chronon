import java.nio.file.Files;
import java.nio.file.Path;
import java.util.zip.GZIPInputStream;

/** Correctness only. No checks or fault injection are run in the timed JVMs. */
public final class OwnerTest {
    static void eq(int a,int b) { if (a!=b) throw new AssertionError(a+" != "+b); }
    static void reject(Runnable action) {
        try { action.run(); }
        catch (IllegalStateException expected) { return; }
        throw new AssertionError("incorrectly accepted");
    }

    static void nested(boolean compact) {
        Owner.World w=new Owner.World(compact);
        Owner.Row r=new Owner.Row();
        var b=w.bank;
        b.set(0,0,5,r);
        b.set(1,0,4,r);
        eq(b.count(0,r),5);
        int[] outer=b.open(false,r);
        outer[0]--;
        eq(b.count(0,r),4);
        int[] inner=b.open(false,r);
        if (outer!=inner) throw new AssertionError("reentry detached");
        inner[1]=1;
        b.close(r);
        eq(b.count(0,r),5);
        reject(()->w.freeze(512));
        outer[1]=0;
        outer[0]++;
        b.close(r);
        eq(b.count(0,r),5);
        eq(b.expanded,compact?0:Owner.N);
        // A failed precondition cancels before the first write.
        int[] full=b.open(false,r);
        full[Owner.M]=64;
        reject(()->Owner.World.transfer(full,0,1));
        eq(full[0],5);
        eq(full[Owner.M],64);
        full[Owner.M]=4;
        b.close(r);

        outer=b.open(false,r);
        inner=b.open(true,r);
        b.close(r);
        b.close(r);
        eq(b.expanded,Owner.N);
        Owner.World.transfer(inner,0,1);
        eq(b.count(0,r),4);
        eq(b.count(1,r),5);
        Owner.World.transfer(outer,1,0);
        eq(b.count(0,r),5);
        eq(b.count(1,r),4);
        reject(()->w.freeze(512));
    }

    static void tag(boolean compact) {
        var w=new Owner.World(compact);
        Owner.Row r=new Owner.Row();
        w.bank.set(0,0,7,r);
        w.swap(1,r);
        eq(w.bank.count(0,r),7);
        eq(w.bank.get(0,0),Owner.decorated(0));
        eq(w.bank.get(0,17),7);
        eq(w.hand[0],0);
        w.swap(1,r);
        eq(w.bank.count(0,r),7);
        eq(w.bank.get(0,0),7);
        eq(w.bank.get(0,17),0);
        eq(w.hand[0],Owner.decorated(0));
    }

    static void invalidPromise() {
        var b=new Owner.Bank(true);
        var r=new Owner.Row();
        b.set(0,0,3,r);
        int[] raw=b.open(false,r);
        b.close(r);
        raw[0]=2;  // Contract violation. This is why unknown callbacks must use retain=true.
        eq(raw[0],2);
        eq(b.count(0,r),3);
    }

    public static void main(String[] args) throws Exception {
        invalidPromise();
        for (boolean compact:new boolean[]{false,true}) {
            nested(compact);
            tag(compact);
            for (int t:Owner.CUTS) {
                String name=(compact?"0A-":"0B-")+t+".bin.gz";
                byte[] raw;
                try (var in=new GZIPInputStream(Files.newInputStream(Path.of(args[0],name)))) {
                    raw=in.readAllBytes();
                }
                Owner.World w=new Owner.World(compact);
                eq(w.restore(raw),t);
                eq(w.work,t==512?1024:0);
                raw[20]^=1;
                reject(()->new Owner.World(compact).restore(raw));
            }
        }
        System.out.println("Nested loans, invalid retention promise, refusal before write, component identity, six loads and six corruptions passed.");
    }
}
