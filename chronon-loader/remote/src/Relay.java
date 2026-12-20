package chronon.live;

import static chronon.live.Ledger.require;

/** One shared native warehouse. No permission to operate a remote physical barrel.
 * A committed delivery goes to the currently executing local port. The other site
 * can be completely absent. No goods are in flight and this receipt carries no credit. */
final class Relay {
    static final int SLOT=99_999_999,MAGIC=0x43480C01;
    static boolean reserved(Depot.Rule r) {
        return r!=null && r.slot()==SLOT && (bank(r.bank()) || bank(r.other()));
    }
    static boolean bank(int value) { return value==0 || value==4; }
    static boolean legal(int port,Depot.Rule r) {
        return !reserved(r) || (port==0 || port==4 || port==5 || port==6) && r.bank()==0 && r.other()==4;
    }
    static int anchor(int port) { return port>=5?5:0; }

    static final class Receipt {
        int winner=-1,bank=-1,item=-1;
        long paid=-1;
        void committed(int p,int address,int kind,long tick) {
            require((p==0 || p==4 || p==5 || p==6) && bank(address) && (kind==1 || kind==2) &&
                    tick>=0 && tick>=paid && tick%8==0);
            winner=p;
            bank=address;
            item=kind;
            paid=tick;
        }
        int[] image() {
            int[] v={MAGIC,winner,bank,item,(int)(paid>>>32),(int)paid,0};
            v[6]=Ledger.checksum(v);
            return v;
        }
        void load(int[] v) {
            require(v.length==7 && v[0]==MAGIC && v[6]==Ledger.checksum(v));
            long t=((long)v[4]<<32)|Integer.toUnsignedLong(v[5]);
            if(t==-1) require(v[1]==-1 && v[2]==-1 && v[3]==-1);
            else committed(v[1],v[2],v[3],t);
        }
        String fields(Depot depot) {
            return " stock="+depot.waiting(1)+","+depot.waiting(2)+" winner="+winner+
                " bank="+bank+" item="+item+" paid="+paid;
        }
    }

    static void record(Engine e,long tick,int port,Depot.Rule r,int bank,int result) {
        if(result<=0 || !r.ship() || !reserved(r)) return;
        require(legal(port,r));
        e.depot.receipt.committed(port,bank,result,tick);
        if(e.trace) System.out.println("LIVE relay="+tick+","+port+","+bank+","+result+","+
                e.depot.waiting(1)+","+e.depot.waiting(2));
    }
}
