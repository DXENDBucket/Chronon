package bridge;

import chronon.host.*;

/** Separate JAR. Its two native input writes are opaque to the retained quantity word. */
public final class Relay implements TickModule {
    private World.Inputs stale;

    public void install(World world) {}

    public void endTick(World w,long now) {
        int step=w.step();
        if (stale!=null) {
            if (stale.valid()) throw new IllegalStateException("scope leaked");
            try { stale.get(0); throw new AssertionError("stale access"); }
            catch (IllegalStateException expected) {
                System.out.println("SH expired="+step);
            }
            stale=null;
        }
        if (step!=8 && step!=12) return;
        int source=step==8?1:0;
        for (int i=0;i<2;i++) {
            w.borrow(i,slots->{
                int from=slots.get(source),to=slots.get(1-source);
                if (from<=0 || to>=64) throw new IllegalStateException("capacity");
                slots.set(source,from-1);
                slots.set(1-source,to+1);
                stale=slots;
            });
        }
    }
}
