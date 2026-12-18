package chronon.live;

/** Only in disposable QA worlds with two explicit JVM flags. No world clock control. */
final class Trial {
    static final int SIZE=8192, LENGTH=256;
    static final int[] WIDTH={0,0,1,16,256,1024,4096,SIZE,SIZE,SIZE,SIZE,SIZE};
    static final int END=LENGTH*WIDTH.length;
    final int[] stones=new int[SIZE];
    static int width(int t) { return WIDTH[(t-1)/LENGTH]; }
    Ledger ledger() {
        int n=Integer.getInteger("chronon.qa.lines",Ledger.LIMIT);
        var b=new Ledger(SIZE,n,n==Ledger.LIMIT?128:1);
        b.route(0,SIZE);
        return b;
    }
    void write(Engine e) {
        int scene=(e.step-1)/LENGTH;
        if(scene<8) return;
        boolean foreign=scene==11;
        if(foreign && (e.step-1)%LENGTH!=0) return;
        int count=scene<10?SIZE/16:SIZE;
        for (int i=0;i<count;i++) {
            e.game.insert(e.ports[scene==9?16*i:i],foreign);
            e.inserted++;
        }
    }
    void finish(Engine e) {
        for(int i=0;i<SIZE;i++) e.game.checkStock(e.ports[i],true,stones[i]);
        var b=e.b;
        Ledger.require(b.admitted==294912 && b.delivered==b.admitted+128 && b.work()==0
            && b.production()==128L*b.n && b.outstanding()==128L*(b.n-1));
        System.out.println("LIVE complete "+e.status()+" production="+b.production());
    }
}
