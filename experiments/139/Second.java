package beta;

import chronon.host.*;

/** Independent producer and downstream consumer. */
public final class Second implements TickModule {
    public void install(World w) {}
    public void endTick(World w,long now) {
        int t=w.step();
        for (int i=0;i<2;i++) {
            var p=w.pair(i);
            System.out.println("SH read="+i+"/"+p.value(2));
            if (t==15) p.watch(null);
            switch (t) {
                case 1,2,8,9,15,16 -> p.press(1);
                case 5,12 -> p.drain();
            }
        }
    }
}
