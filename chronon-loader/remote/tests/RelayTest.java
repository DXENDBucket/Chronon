package chronon.live;

import static chronon.live.Ledger.require;
import java.util.Arrays;

public final class RelayTest {
    static void reject(int[] v) {
        try { new Relay.Receipt().load(v); }
        catch(IllegalStateException ex) { return; }
        throw new AssertionError();
    }
    public static void main(String[] args) {
        var rule=new Depot.Rule(0,Relay.SLOT,0,2,4);
        for(int p=0;p<Layout.MAX;p++) {
            require(Relay.legal(p,rule)==(p==0 || p==4 || p==5 || p==6));
            require(!Relay.legal(p,new Depot.Rule(0,Relay.SLOT,0,2)));
            require(!Relay.legal(p,new Depot.Rule(5,Relay.SLOT,0,2,4)));
            require(Relay.legal(p,new Depot.Rule(0,7,0,2,4)));
        }
        var receipt=new Relay.Receipt();
        for(int i=0;i<64;i++) {
            var v=receipt.image();
            var copy=new Relay.Receipt();
            copy.load(v);
            require(Arrays.equals(copy.image(),v));
            for(int j=0;j<v.length;j++) {
                v[j]^=1;
                reject(v);
                v[j]^=1;
            }
            receipt.committed(i%2==0?4:6,i%3==0?0:4,1+i%2,8L*i+(1L<<35));
        }
        int[] bad=receipt.image();
        bad[1]=7;
        bad[6]=Ledger.checksum(bad);
        reject(bad);
        System.out.println("RELAY bindings=1024 images=64 rejected=449");
    }
}
