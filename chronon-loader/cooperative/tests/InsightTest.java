package chronon.live;

import java.util.Arrays;
import static chronon.live.Ledger.require;

public final class InsightTest {
    static int step(Ledger l,long time,boolean online) {
        return l.advance(time,false,(a,b)->online,(cost,a,b)->a>=cost?1:b>=cost?2:0,
                (mode,a,b)->a>0 && (mode==0 || mode==1)?1:b>0 && (mode==0 || mode==2)?2:0);
    }

    static void motor() {
        var l=new Ledger();
        l.motor=new Insight.Motor();
        step(l,8,true);
        require(l.motor.stage(8,0).equals("IDLE"));
        l.take(0,1);
        step(l,16,true);
        require(l.motor.stage(16,0).equals("ENERGY"));
        l.grid.mode[0]=3;
        step(l,24,true);
        require(l.motor.stage(24,0).equals("PAUSE"));
        l.grid.mode[0]=2;
        step(l,32,true);
        require(l.motor.stage(32,0).equals("FILTER"));
        l.grid.mode[0]=1;
        step(l,40,false);
        require(l.motor.stage(40,0).equals("OFFLINE"));
        for(int i=0;i<16;i++) {
            if(i!=0) l.take(0,1);
            l.take(0,3);
        }
        for(int i=0;i<18;i++) {
            step(l,48+8*i,true);
            require(l.motor.stage(48+8*i,0).equals("WORK"));
        }
        step(l,192,true);
        require(l.motor.stage(192,0).equals("FULL"));
        require(l.motor.stage(200,0).equals("IDLE"));
    }

    static void equivalence() {
        var rng=new java.util.Random(228);
        Ledger a=new Ledger(),b=new Ledger();
        b.motor=new Insight.Motor();
        for(long t=8;t<=8*4096;t+=8) {
            for(int i=0;i<5;i++) {
                int raw=rng.nextInt(4);
                if(raw!=0 && a.accepts(i,raw)) { a.take(i,raw); b.take(i,raw); }
                a.grid.mode[i]=b.grid.mode[i]=rng.nextInt(4);
                a.grid.main[i]=b.grid.main[i]=rng.nextInt(5);
                a.grid.backup[i]=b.grid.backup[i]=rng.nextInt(5);
                int kind=a.next(i);
                if(kind!=0 && rng.nextBoolean()) { a.give(i,kind); b.give(i,kind); }
            }
            boolean online=rng.nextBoolean();
            require(step(a,t,online)==step(b,t,online));
            require(Arrays.equals(a.image(),b.image()) && Arrays.equals(a.grid.image(),b.grid.image()));
        }
    }

    static void chunks() throws InterruptedException {
        var d=new Layout.Dock(-17,0,-1,0);
        var e=new Layout.Dock(-20,0,-1,1);
        var spare=new Layout.Dock(0,0,0,2);
        long k=Activity.key(d);
        require((int)k==-2 && (int)(k>>>32)==-1 && k==Activity.key(e));
        Object world=new Object();
        var a=new Activity(world);
        a.start();
        a.watch(d);
        a.watch(e);
        a.watch(spare);
        Activity.begin();
        Activity.mark(world,k,Activity.SIM);
        Activity.mark(world,k,Activity.SPAWN);
        Activity.mark(new Object(),k,Activity.SEND);
        var thread=new Thread(()->Activity.mark(world,k,Activity.SEND));
        thread.start();
        thread.join();
        require(a.seen(0)==-1 && a.flags(d,0)==0);
        a.finish(8);
        require(a.seen(0)==8 && a.flags(d,0)==3 && a.flags(spare,0)==0);
        a.drop(d);
        Activity.begin();
        Activity.mark(world,k,Activity.SEND);
        require(a.seen(0)==8 && a.flags(e,0)==3);
        a.watch(d);
        long joined=a.joined();
        a.finish(9);
        require(a.flags(e,0)==4 && a.flags(d,joined)==0 && a.seen(joined)==-1);
        Activity.begin();
        a.finish(10);
        require(a.flags(e,0)==0 && a.seen(joined)==10 && a.flags(d,joined)==0);
        a.drop(d);
        a.drop(e);
        Activity.begin();
        Activity.mark(world,k,Activity.SIM);
        a.finish(11);
        a.watch(d);
        require(a.flags(d,0)==0);
    }

    public static void main(String[] args) throws InterruptedException {
        motor();
        equivalence();
        chunks();
        System.out.println("INSIGHT reasons=7 matchedWaves=4096 dimensions=2 actorIsolation=true");
    }
}
