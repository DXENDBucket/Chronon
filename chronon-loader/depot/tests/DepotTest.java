package chronon.live;

import java.util.*;
import static chronon.live.Ledger.require;

public class DepotTest {
    static void reject(Depot depot,Ledger ledger,Layout docks,int i,int value) {
        var raw=depot.image();
        raw[i]=value;
        raw[raw.length-1]=Ledger.checksum(raw);
        try { Depot.restore(raw,ledger,docks); }
        catch(IllegalArgumentException|IllegalStateException ok) { return; }
        throw new AssertionError("accepted "+i);
    }
    public static void main(String[] args) {
        var d=new Depot();
        var b=new Ledger();
        var docks=new Layout();
        docks.attach(0,new Layout.Dock(1,2,3,0));
        var r=new Depot.Rule(1023,Depot.LIMIT-1,1,0);
        var o=new Depot.Rule(1023,Depot.LIMIT-1,0,2);
        require(!Depot.local(0,0,r,Layout.BOTH) && !Depot.local(0,0,o,Layout.OUT));
        require(Depot.local(0,0,r,Layout.IN) && Depot.local(0,0,null,Layout.BOTH));
        require(!Depot.local(0,1,null,Layout.IN));
        d.route(0,r);
        for(int j=1;j<=2;j++) {
            b.take(0,j);
            b.take(0,3);
            for(int k=0;k<3;k++) b.advance();
        }
        require(d.store(r,b,0)==1 && d.store(r,b,0)==-3 && b.next(0)==2);
        require(d.pick(o,(f,x,y)->y>0?2:0)==0 && d.count(o)==1);
        reject(d,b,docks,4,0); // inventory disagrees with totals
        reject(d,b,docks,11,1); // rule attached to unbound port
        reject(d,b,docks,13,Depot.LIMIT);
        reject(d,b,docks,17,Depot.LIMIT);
        reject(d,b,docks,18,0);
        reject(d,b,docks,19,2);
        d.delivered(new Depot.Rule(1023,Depot.LIMIT-1,0,0),1);
        require(d.size()==0 && d.store(r,b,0)==2);
        d.route(0,null);
        var rng=new Random(209);
        var model=new HashMap<Integer,int[]>();
        for(int k=0;k<16384;k++) {
            int slot=rng.nextInt(64)*1_500_000;
            var values=model.computeIfAbsent(slot,key->new int[2]);
            int kind=rng.nextInt(2)+1;
            if(values[0]+values[1]<48 && rng.nextBoolean()) {
                b.take(0,kind); b.take(0,3);
                for(int j=0;j<3;j++) b.advance();
                require(d.store(new Depot.Rule(0,slot,48,0),b,0)==kind);
                values[kind-1]++;
            } else {
                var get=new Depot.Rule(0,slot,0,kind);
                int q=d.pick(get,(f,x,y)->(f==1?x:y)>0?f:0);
                require(q==(values[kind-1]>0?kind:0));
                if(q!=0) {
                    d.delivered(get,q);
                    values[q-1]--;
                }
            }
            if(k%32==0) {
                var image=d.image();
                d=Depot.restore(image,Ledger.restore(b.image()),docks);
                require(Arrays.equals(image,d.image()));
            }
            int n=values[0]+values[1];
            require(d.balance(0,slot).equals(values[0]+","+values[1]+","+(n==0?0:48)));
        }
        System.out.println("Depot transfers=16384 restarts=512 corrupt=6");
    }
}
