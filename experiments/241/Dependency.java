package chronon.live;

import java.util.*;
import java.util.concurrent.CompletableFuture;
import static chronon.live.Life.*;

/** Observe the actual future chosen by waitForScheduledLayer. No synthetic completions. */
public final class Dependency {
    record Source(Node holder,int level) {}
    static final class Wait {
        final IdentityHashMap<CompletableFuture<?>,Source> sources=new IdentityHashMap<>();
        CompletableFuture<?> key;
        int sequence;
        boolean observed;
    }
    static final Map<Task,Wait> waits=new IdentityHashMap<>();

    public static void add(Object task,Object node,int status,CompletableFuture<?> f) {
        Task t=(Task)task;
        if(t==null || !t.watched) return;
        synchronized(Life.class) {
            waits.computeIfAbsent(t,k->new Wait()).sources.put(f,new Source((Node)node,status));
        }
    }
    // Called by the existing observer under Life.class.
    static void returned(Task t,CompletableFuture<?> f) {
        if(f==null) {waits.remove(t);return;}
        Wait w=waits.computeIfAbsent(t,k->new Wait());
        Source s=w.sources.get(f);
        w.key=f;w.observed=false;
        row("dependency",s==null?null:s.holder(),t.id,++w.sequence,s==null?-1:s.level());
    }
    public static void dispatch(Object task,int kind) {
        Task t=(Task)task;
        if(t==null || !t.watched) return;
        synchronized(Life.class) {
            Wait w=waits.get(t);
            row(kind==1?"continuation":"submit",null,t.id,w==null?0:w.sequence,
                w==null?-1:status(w.key));
            if(w!=null && kind==1) w.observed=true;
        }
    }
    static void boundary() {
        for(var entry:waits.entrySet()) {
            Wait w=entry.getValue();
            if(w.observed || w.key==null || w.key.getClass()!=CompletableFuture.class) continue;
            int code=status(w.key);
            if(code!=0) w.observed=true;
            row("sample",null,entry.getKey().id,w.sequence,code);
        }
    }
}
