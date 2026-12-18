package alpha;

import chronon.host.*;

/** A installs a one-tick listener after its own delivery, before B attempts the next one. */
public final class First implements TickModule {
    public void install(World w) {}
    public void endTick(World w,long now) {
        int t=w.step();
        for (int i=0;i<2;i++) {
            var p=w.pair(i);
            switch (t) {
                case 1,2,8,9,15,16 -> p.press(0);
            }
            if (t==1 || t==8 || t==9 || t==15) {
                p.watch(frame->{
                    int seen=frame.value(2);
                    System.out.println("SH gate="+seen);
                    if (t==1 && seen==1) {
                        frame.drain();
                        return true;
                    }
                    if (t==8 && frame.inspect()!=seen) throw new IllegalStateException("raw read");
                    return (seen&1)!=0 && t==9;
                });
            }
        }
    }
}
