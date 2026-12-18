package chronon.live;

/** Matched real 20 TPS sequence. Any test stock lives only in this process and its disposable world. */
final class Trial {
    static final int SIZE=8192, LENGTH=128, END=9*LENGTH;
    final int[] stones=new int[SIZE];
    static int width(int t) { return t<=LENGTH?0:SIZE; }
    Ledger ledger() { return new Ledger(SIZE,Ledger.LIMIT,1); }
    // One bit per adjacent pair, deterministic and independent of the implementation.
    static int bit(int pair,int pulse) {
        int h=pair*0x9e3779b9+pulse*0x7f4a7c15;
        h^=h>>>16;
        h*=0x7feb352d;
        h^=h>>>15;
        return h&1;
    }
    void write(Engine e) {
        int scene=(e.step-1)/LENGTH;
        int pulse=(e.step-1)%LENGTH/8;
        if(scene==2 || (scene==8 && pulse!=0)) return;
        for(int i=0;i<SIZE;i++) {
            boolean write=switch(scene) {
                case 1 -> i<SIZE/2;
                case 3 -> i%16==0;
                case 4,8 -> true;
                case 5 -> (i&1)==0;
                case 6 -> (i&1)==(pulse&1);
                case 7 -> (i&1)==bit(i/2,pulse);
                default -> throw new AssertionError();
            };
            if(write) {
                e.game.insert(e.ports[i],scene==8);
                e.inserted++;
            }
        }
    }
    void finish(Engine e) {
        for(int i=0;i<SIZE;i++) e.game.checkStock(e.ports[i],true,stones[i]);
        var b=e.b;
        Ledger.require(b.admitted==401408 && b.delivered==b.admitted && b.work()==0
            && b.production()==128L*b.n && b.outstanding()==128L*b.n && b.records()==0);
        System.out.println("LIVE complete "+e.status()+" production="+b.production());
    }
}
