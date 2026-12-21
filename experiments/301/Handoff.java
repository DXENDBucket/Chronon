package chronon.live;

import java.util.concurrent.Executor;

/** Distinguish an occupied mailbox from a permit that already went to the executor. */
public final class Handoff implements Executor {
    static final ThreadLocal<Handoff> owner=new ThreadLocal<>();
    static final ThreadLocal<Turn> current=new ThreadLocal<>();
    record Turn(long issued,long start,long source) {}
    final Executor pool;
    Handoff(Executor pool){this.pool=pool;}
    public static Executor attach(Executor original){return new Handoff(original);}
    public void execute(Runnable task){
        if(Visit.tick<100 || Visit.tick>260){
            pool.execute(task);
            return;
        }
        long source=Scans.thread(),issued=Scans.now();
        pool.execute(()->{
            long start=Scans.now();
            if(owner.get()!=null)throw new IllegalStateException("nested IO");
            owner.set(this);
            current.set(new Turn(issued,start,source));
            try{task.run();}finally{current.remove();owner.remove();}
        });
    }
    static void stamp(Scans.Slot s){
        Turn t=current.get();
        if(t!=null){s.issued=t.issued;s.start=t.start;s.source=t.source;}
    }
}
