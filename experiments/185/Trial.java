package chronon.live;

/** Inputs rotate. All observers run in the same uninterrupted, read-only interval after the port commit. */
final class Trial {
    static final int SIZE=8192, LENGTH=128, END=8*LENGTH;
    static final int[] VIEWERS={1,0,1,2,4,8,16,32};
    static int width(int t) { return SIZE; }
    final boolean share=Boolean.getBoolean("chronon.share");
    final int[] cache=share?new int[SIZE]:null;
    final int[] stones=new int[SIZE];
    long viewNs,answer;
    int subscribers,queries;
    Ledger ledger() { return new Ledger(SIZE,Ledger.LIMIT,1); }

    void write(Engine e) {
        int pulse=(e.step-1)/8;
        if(pulse==127) return;
        for(int i=pulse%8;i<SIZE;i+=8) {
            e.game.insert(e.ports[i],false);
            e.inserted++;
        }
    }
    void inspect(Engine e) {
        long a=System.nanoTime();
        subscribers=VIEWERS[(e.step-1)/LENGTH];
        queries=0;
        long result=0;
        for(int viewer=0;viewer<subscribers;viewer++) {
            int limit=1+(viewer%16);
            long digest=0;
            for(int i=0;i<SIZE;i++) {
                int value;
                if(share && viewer!=0) value=cache[i];
                else {
                    value=e.game.units(e.ports[i]);
                    if(share) cache[i]=value;
                    queries++;
                }
                // Each consumer uses its own threshold. Preserve both the order and exact inventory.
                digest=digest*31+2L*value+(value>=limit?1:0);
            }
            result=result*1000003+digest+viewer;
        }
        answer=result;
        viewNs=System.nanoTime()-a;
    }
    void finish(Engine e) {
        for(int i=0;i<SIZE;i++) e.game.checkStock(e.ports[i],false,stones[i]);
        var b=e.b;
        Ledger.require(b.admitted==130048 && b.delivered==b.admitted && b.work()==0 && b.records()==0
                && b.production()==128L*b.n && b.outstanding()==128L*b.n);
        System.out.println("LIVE complete "+e.status()+" production="+b.production());
    }
}
