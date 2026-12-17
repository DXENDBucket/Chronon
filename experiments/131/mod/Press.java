package line;

import chronon.host.*;

public final class Press implements TickModule {
    private Engine state;
    private long last;
    private int step;
    public void install(World w) {
        w.command("chronon_arm",()->{
            if (state!=null) throw new IllegalStateException("armed");
            long saved=w.read("chronon:line");
            state=new Engine(w.gate(),System.getProperty("policy").charAt(0),saved);
            last=w.time();
            System.out.println("LINE armed="+saved+" latch="+w.read("chronon:gate"));
        });
    }
    public void endTick(World w,long time) {
        if (state==null || last==time) return;
        if (time!=last+1) throw new IllegalStateException("skipped tick");
        last=time;
        state.tick(w.ports());
        long work=state.save();
        w.store("chronon:line",work);
        System.out.println("LINE tick="+(++step)+" time="+time+" work="+work+" canceled="+state.canceled+
                " made="+state.made+" reads="+state.reads+" probes="+state.probes+" batches="+state.batches);
    }
}
