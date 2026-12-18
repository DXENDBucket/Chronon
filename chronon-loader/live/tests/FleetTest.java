package chronon.live;

import java.util.*;

public final class FleetTest {
    static class Lane {
        int reserve,supply=64,hopper,press,product,t;
        Lane(int stacks) { reserve=(stacks-1)*64; }
        void step() {
            if (t%512==0 && t>0 && reserve>0) {
                if (supply!=0) throw new AssertionError("refill");
                reserve-=64;
                supply+=64;
            }
            if (t%8==0) {
                if (press!=0) { press--; product++; }
                if (hopper!=0) { hopper--; press++; }
                if (supply!=0) { supply--; hopper++; }
            }
            t++;
        }
        Fleet.Counts state() { return new Fleet.Counts(reserve,supply,hopper,press,product); }
    }

    static void reject(int[] data) {
        try { Fleet.restore(data,false); }
        catch (IllegalArgumentException ok) { return; }
        throw new AssertionError("invalid snapshot");
    }

    public static void main(String[] args) {
        long reads=0;
        for(int depth:new int[]{1,2,24}) {
            int n=31;
            var f=new Fleet(n,depth,false);
            var g=new Fleet(n,depth,true);
            var lanes=new Lane[n];
            Arrays.setAll(lanes,i->new Lane(depth));
            var random=new Random(171);
            for (int tick=0;tick<f.end+700;tick++) {
                int target=tick<81?0:random.nextInt(n);
                boolean hold=tick<f.end && (tick<81 || random.nextBoolean());
                f.select(target); g.select(target);
                long expected=0;
                for (int i=0;i<n;i++) {
                    int prev=lanes[i].product;
                    if (i!=target || !hold) lanes[i].step();
                    expected+=lanes[i].product-prev;
                }
                if (f.advance(hold)!=expected || g.advance(hold)!=expected ||
                    !Arrays.equals(f.snapshot(),g.snapshot())) throw new AssertionError("counts");
                if (tick%17==0) {
                    f=Fleet.restore(f.snapshot(),false);
                    g=Fleet.restore(g.snapshot(),true);
                }
                for(int i=0;i<n;i++) {
                    var a=f.state(i);
                    if (!a.equals(lanes[i].state()) || !a.equals(g.state(i)) ||
                        a.reserve()+a.supply()+a.hopper()+a.press()+a.product()!=64*depth)
                        throw new AssertionError(tick+" "+i);
                    reads++;
                }
            }
            if (!f.complete() || f.products()!=n*depth*64L || f.exceptions()!=0) throw new AssertionError("end");
        }
        var f=new Fleet(311296,2,false);
        f.select(13280);
        for (int i=0;i<1033;i++) f.advance(i>=500 && i<514);
        if (f.exceptions()!=1 || f.snapshot().length!=8 || f.state(13280).product()!=126)
            throw new AssertionError("locality");
        var data=f.snapshot();
        for(int k=0;k<data.length;k++) {
            var bad=data.clone();
            bad[k]=-1;
            reject(bad);
        }
        var dup=Arrays.copyOf(data,10);
        dup[8]=dup[6];dup[9]=dup[7];
        reject(dup);
        System.out.println("Fleet oracle reads="+reads+" corruptions=9");
    }
}
