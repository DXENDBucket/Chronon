package chronon.live;

import java.util.Arrays;

/**
 * Closed trial. Outputs can change in exactly two places: confirmed engine
 * deliveries and our reversible inter-reader transfers. No player, hopper,
 * random loot, unload, or external mod has access to this laboratory fixture.
 */
final class Trial {
    static final int SIZE=8192, END=1024;
    static final int[] FAN={1,32,64,3,3,3,3,3};
    static final int[] PAIRS={0,0,0,1,256,256,4096,1};
    static int width(int t) { return SIZE; }

    final char strategy=System.getProperty("chronon.viewer","R").charAt(0);
    final int[] stones=new int[SIZE];
    final int[] stock=strategy=='R'?null:new int[SIZE];
    final boolean[] valid=strategy=='I' || strategy=='D'?new boolean[SIZE]:null;
    int subscribers,queries,edits;
    long answer,viewNs,moveNs,intermediate;

    Ledger ledger() { return new Ledger(SIZE,Ledger.LIMIT,1); }

    void write(Engine e) {
        int pulse=(e.step-1)/8;
        if(pulse==127) return;
        for(int i=pulse%8;i<SIZE;i+=8) {
            e.game.insert(e.ports[i],false);
            e.inserted++;
        }
    }

    void delivered(int i) {
        stones[i]++;
        note(i,1);
    }

    private void note(int i,int delta) {
        if(valid==null) return;
        if(strategy=='D' && valid[i]) {
            int next=stock[i]+delta;
            Ledger.require(next>=0 && next<=27*64);
            stock[i]=next;
        } else valid[i]=false;
    }

    // Adjacent bucket pairs are disjoint. Transfers never overlap engine writes.
    // A known callback reports successful targets. An opaque callback must be
    // bracketed and invalidates the whole view even when it touches just two.
    private void relay(Engine e,int scene,boolean undo) {
        long start=System.nanoTime();
        boolean opaque=scene==7;
        int stride=scene==5?32:2;
        for(int i=0;i<PAIRS[scene]*stride;i+=stride) {
            int from=undo?i+1:i, to=undo?i:i+1;
            e.game.relay(e.ports[from],e.ports[to]);
            edits+=2;
            if(valid!=null && !opaque) {
                note(from,-1);
                note(to,1);
            }
        }
        if(opaque && valid!=null) Arrays.fill(valid,false);
        moveNs+=System.nanoTime()-start;
    }

    void inspect(Engine e) {
        long a=System.nanoTime();
        int scene=(e.step-1)/128;
        subscribers=FAN[scene];
        queries=edits=0;
        moveNs=intermediate=0;
        long result=0;
        for(int viewer=0;viewer<subscribers;viewer++) {
            boolean changed=PAIRS[scene]!=0 && viewer>0;
            if(changed) relay(e,scene,viewer==2);
            int limit=1+viewer%16;
            long digest=0;
            for(int i=0;i<SIZE;i++) {
                int value;
                if(valid!=null ? valid[i] : strategy=='S' && viewer>0 && !changed) {
                    value=stock[i];
                } else {
                    value=e.game.units(e.ports[i]);
                    if(stock!=null) stock[i]=value;
                    if(valid!=null) valid[i]=true;
                    queries++;
                }
                digest=digest*31+2L*value+(value>=limit?1:0);
            }
            if(viewer==1) intermediate=digest;
            result=result*1000003+digest+viewer;
        }
        answer=result;
        viewNs=System.nanoTime()-a-moveNs;
    }

    void finish(Engine e) {
        for(int i=0;i<SIZE;i++) e.game.checkStock(e.ports[i],false,stones[i]);
        var b=e.b;
        Ledger.require(b.admitted==130048 && b.delivered==b.admitted && b.work()==0 &&
                b.records()==0 && b.production()==128L*b.n && b.outstanding()==128L*b.n);
        System.out.println("LIVE complete "+e.status()+" production="+b.production());
    }
}
