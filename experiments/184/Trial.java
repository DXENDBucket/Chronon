package chronon.live;

import java.io.IOException;
import java.nio.file.*;

/** 800 real cycles. The last drains. Unchanged identity binding is certified at construction. */
final class Trial {
    static final int SIZE=8192, END=6400;
    final int[] stones=new int[SIZE];
    static int width(int t) { return SIZE; }
    Ledger ledger() {
        return Boolean.getBoolean("chronon.dense")?new Dense(SIZE,Ledger.LIMIT,128):new Ledger(SIZE,Ledger.LIMIT,128);
    }
    void write(Engine e) {
        int pulse=(e.step-1)/8;
        if(pulse==799) return;
        int stride=pulse>=64 && pulse<256?16:pulse>=512 && pulse<640?2:1;
        int offset=stride==2?pulse%2:0;
        for(int i=offset;i<SIZE;i+=stride) {
            e.game.insert(e.ports[i],false);
            e.inserted++;
        }
    }
    void finish(Engine e) {
        for(int i=0;i<SIZE;i++) e.game.checkStock(e.ports[i],false,stones[i]);
        var b=e.b;
        Ledger.require(b.admitted==4546560 && b.delivered==b.admitted && b.work()==0
            && b.production()==128L*b.n && b.outstanding()==128L*b.n && b.records()==0);
        try {
            var path=Path.of("world/data/command_storage_chronon.dat");
            if(Files.exists(path)) Files.copy(path,Path.of("automatic.dat"));
        } catch(IOException ex) { throw new IllegalStateException(ex); }
        System.out.println("LIVE complete "+e.status()+" production="+b.production());
    }
}
