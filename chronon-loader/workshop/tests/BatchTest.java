package chronon.live;

import java.util.*;

public final class BatchTest {
    static class Lane {
        int sent,reserve,supply=64,hopper,press,product,t;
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
        Batch.Balance state() { return new Batch.Balance(reserve,supply,hopper,press,product-sent,sent); }
    }

    static void invalid(Batch.Image image) {
        try { Batch.restore(image,false); }
        catch (IllegalArgumentException | IndexOutOfBoundsException ok) { return; }
        throw new AssertionError("accepted corrupt image");
    }

    public static void main(String[] args) {
        var first=new Batch(1,1,false);
        for (int t=0;t<17;t++) first.advance(false);
        first.sentOne();
        for (int i=0;i<8;i++) if (first.advance(true)!=0 || first.available()!=0)
            throw new AssertionError("a hold replayed a past delivery");
        first=Batch.restore(first.image(),false);
        for (int i=1;i<=8;i++) if (first.advance(false)!=(i==8?1:0))
            throw new AssertionError("incorrect resume");
        long reads=0;
        for (int depth:new int[]{1,2,24}) for (int size:new int[]{1,2,31}) {
            var group=new BitSet();
            if (size>1) group.set(0,size/2);
            var fast=new Batch(size,depth,false,group);
            var scan=new Batch(size,depth,true,group);
            Lane[] lanes=new Lane[size];
            Arrays.setAll(lanes,i->new Lane(depth));
            var random=new Random(size*37+depth);
            var saved=fast.image();
            for(int k=0;k<depth*1500+1400;k++) {
                int id=k<100?0:random.nextInt(size);
                fast.select(id);
                scan.select(id);
                boolean hold=k<100 || (k<fast.end+150 && random.nextBoolean());
                for (int i=0;i<size;i++) if ((k>=8 || !group.get(i)) && lanes[i].t<fast.end && (i!=id || !hold)) lanes[i].step();
                if (fast.advance(hold)!=scan.advance(hold)) throw new AssertionError("produce "+size+"x"+depth+" t="+k+" hold="+hold+" target="+id+" age="+fast.age(id)+" made="+fast.made()+"/"+scan.made());
                var lane=lanes[id];
                if (random.nextBoolean() && lane.product>lane.sent) {
                    fast.sentOne(); scan.sentOne(); lane.sent++;
                }
                int made=0,sent=0;
                for(int i=0;i<size;i++) {
                    var l=lanes[i];
                    if (!fast.balance(i).equals(l.state()) || !scan.balance(i).equals(l.state())
                            || fast.age(i)!=l.t || scan.age(i)!=l.t) throw new AssertionError("state "+k+"/"+i);
                    made+=l.product;
                    sent+=l.sent;
                    reads++;
                }
                var f=fast.image();
                var g=scan.image();
                if (made!=fast.made() || sent!=fast.sent() || !Arrays.equals(f.head(),g.head()) ||
                        !Arrays.equals(f.other(),g.other())) throw new AssertionError("ledger");
                if (k%23==9) {
                    fast=Batch.restore(f,false); scan=Batch.restore(g,true);
                }
                if (fast.complete()) break;
            }
            if (!fast.complete() || fast.made()!=size*64*depth || Batch.restore(saved,false).made()!=0)
                throw new AssertionError("end");
        }
        for(int step:new int[]{1,10}) {
            var group=new BitSet();
            for (int i=0;i<100000;i++) group.set(i*step);
            var batch=new Batch(1000000,2,false,group);
            for(int k=0;k<1041;k++) {
                batch.advance(false);
                if (k==3 || k==505 || k==1032) batch=Batch.restore(batch.image(),false);
                if (k==16 && batch.made()!=900000) throw new AssertionError("cohort");
            }
            if (!batch.complete() || batch.image().mask().length!=(step==1?3:31251)) throw new AssertionError("mask");
        }
        var b=new Batch(1000000,2,false);
        for(int i=0;i<1034;i++) {
            if (i<1024) b.select(i);
            b.advance(i<1024);
        }
        if (!b.complete() || b.made()!=128000000 || b.changed()!=1024) throw new AssertionError("million");
        var snap=b.image();
        for(int i=0;i<128;i++) b.sentOne();
        if (b.image().other()!=snap.other() || Batch.restore(snap,false).sent()!=0)
            throw new AssertionError("historical publication");
        try { b.sentOne(); throw new AssertionError("overdraft"); }
        catch(IllegalArgumentException ok) {}
        for(int k=0;k<snap.head().length;k++) {
            int[] bad=snap.head().clone();
            bad[k]=-1;
            invalid(new Batch.Image(bad,snap.other(),snap.mask()));
        }
        int[] bad=snap.other().clone();
        bad[0]++;
        invalid(new Batch.Image(snap.head(),bad,snap.mask()));
        System.out.println("Batch oracle reads="+reads+" corruptions=12");
    }
}
