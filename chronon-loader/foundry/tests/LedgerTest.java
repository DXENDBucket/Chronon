package chronon.live;

import java.util.*;

public final class LedgerTest {
    static void check(boolean v) { if (!v) throw new AssertionError(); }
    public static void main(String[] args) {
        var b=new Ledger(4,0,1);
        int[] ready=new int[79],work=new int[79];
        var random=new Random(181397);
        int reads=0;
        for(int t=0;t<6000;t++) {
            b.startWave();
            for(int i=0;i<79;i++) { ready[i]+=work[i]; work[i]=0; }
            for(int p=0;p<4;p++) {
                int id=random.nextInt(79);
                b.route(p,id);
                if(random.nextInt(5)==0) continue;
                if(random.nextBoolean() && ready[id]>0) { b.give(id); ready[id]--; }
                if(work[id]==0 && ready[id]<128) { b.take(id); work[id]=1; }
                if(t%17==0) b=Ledger.restore(b.image());
            }
            long sum=0;
            for(int i=0;i<79;i++) {
                check(b.ready(i)==ready[i] && b.waiting(i)==work[i]);
                sum+=ready[i]+work[i];
                reads++;
            }
            check(sum==b.outstanding());
        }
        b=new Ledger(4,100000000,128);
        for(int t=1;t<=256;t++) {
            b.startWave();
            long sum=0;
            for(int k=0;k<128;k++) sum+=Math.clamp(t-k,0,128);
            check(sum*781250==b.production());
        }
        check(b.production()==12800000000L);
        b.give(4); b.take(4);
        b=Ledger.restore(b.image());
        check(b.waiting(4)==1 && b.ready(4)==127 && b.records()==1);
        b.startWave();
        check(b.ready(4)==128 && b.records()==0);
        var cut=b.image();
        for(int k=0;k<cut.length;k++) {
            var v=cut.clone(); v[k]^=1;
            try { Ledger.restore(v); throw new AssertionError(); }
            catch(IllegalStateException ok) {}
        }
        System.out.println("Ledger reads="+reads+" cuts="+cut.length);
    }
}
