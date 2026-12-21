package chronon.live;

import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import java.io.*;

/** One token per real Executor.execute; runner can start even before execute returns. */
public final class Handoff implements Executor {
    static final ThreadLocal<Turn> current=new ThreadLocal<>();
    static final AtomicInteger ids=new AtomicInteger();
    static final ConcurrentLinkedQueue<Turn> turns=new ConcurrentLinkedQueue<>();
    static {
        Runtime.getRuntime().addShutdownHook(new Thread(Handoff::save));
    }
    static final class Turn {
        int mailbox,seq,kind,x,z;
        long issued,start,source,owner,enter,exit,stop,begin,cost;
    }
    final Executor pool;
    final int id=ids.incrementAndGet();
    int seq;
    Handoff(Executor pool){this.pool=pool;}
    public static Executor attach(Executor original){return new Handoff(original);}
    public void execute(Runnable task){
        if(Visit.tick<116 || Visit.tick>246){
            pool.execute(task);
            return;
        }
        Turn t=new Turn();
        t.mailbox=id;t.seq=++seq;t.source=Scans.thread();t.issued=Scans.now();
        pool.execute(()->{
            t.start=Scans.now();t.owner=Scans.thread();
            if(current.get()!=null)throw new IllegalStateException("nested IO");
            current.set(t);
            try{task.run();}finally{
                t.stop=Scans.now();current.remove();turns.add(t);
            }
        });
    }
    public static void begin(int kind,int x,int z){
        Turn t=current.get();
        if(t!=null){
            if(t.kind!=0 && !(t.kind==4 && kind==5))throw new IllegalStateException("double service");
            t.kind=kind;t.x=x;t.z=z;t.enter=Scans.now();t.begin=Scope.cycles();
        }
    }
    public static void end(){
        Turn t=current.get();
        if(t!=null){t.exit=Scans.now();t.cost=Scope.cycles()-t.begin;}
    }
    static void stamp(Scans.Slot s){
        Turn t=current.get();
        if(t!=null){
            s.issued=t.issued;s.start=t.start;s.source=t.source;
            s.seq=t.seq;s.box=t.mailbox;
        }
    }
    static void save(){
        try(var out=new PrintWriter("turns302.csv","UTF-8")){
            out.println("box,seq,source,io,kind,x,z,issued,start,enter,exit,stop,cycles");
            for(Turn t:turns)out.println(t.mailbox+","+t.seq+","+t.source+","+t.owner+","+t.kind+","+t.x+","+t.z+","+
                t.issued+","+t.start+","+t.enter+","+t.exit+","+t.stop+","+t.cost);
            if(out.checkError())throw new IOException();
        }catch(IOException e){throw new UncheckedIOException(e);}
    }
}
