package example;
import chronon.live.Module;

/** A read-only downstream subscriber checks every physical transfer or veto. */
public final class Panel implements Module {
    public void install(Plan plan) {
        plan.observe((cell,time,before,after,cancelled)->{
            if (after!=before+(cancelled?0:1)) throw new IllegalStateException("unexpected press result");
            if (Boolean.getBoolean("chronon.trace"))
                System.out.println("LIVE event="+time+","+cell+","+(cancelled?"cancel":"finish")+","+before+","+after);
        });
    }
}
