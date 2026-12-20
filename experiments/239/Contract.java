package chronon.live;

import java.util.*;
import java.util.concurrent.*;
import java.util.function.*;

class Probe {
    static final com.sun.management.ThreadMXBean bean=
        (com.sun.management.ThreadMXBean)java.lang.management.ManagementFactory.getThreadMXBean();
}

public final class Contract {
    static class Foreign extends CompletableFuture<Void> {
        int requests;
        @Override public CompletableFuture<Void> thenRunAsync(Runnable r,Executor q) {
            requests++;
            return super.thenRunAsync(r,q);
        }
    }
    static final ArrayDeque<Runnable> queue=new ArrayDeque<>();
    static final ArrayList<String> events=new ArrayList<>();
    static final Executor service=queue::add;
    static final CompletableFuture<Void> ok=CompletableFuture.completedFuture(null);
    static void eq(boolean value) {if(!value) throw new AssertionError(events);}
    static void post(CompletableFuture<?> f,String name,Executor ex,Runnable action) {
        Direct.post(f,()->{events.add("job"+name);action.run();},ex,(x,t)->{
            events.add("listener"+name+(t==null?"":"/"+t.getClass().getSimpleName()+"/"+
                    t.getCause().getClass().getSimpleName()));
            if(name.equals("E")) throw new AssertionError("logger");
        },name,0L);
    }
    static void drain() {while(!queue.isEmpty()) queue.remove().run();}
    public static void main(String[] args) {
        var pending=new CompletableFuture<Void>();
        var foreign=new Foreign();foreign.complete(null);
        var cancelled=new CompletableFuture<Void>();cancelled.cancel(false);
        eq(!Direct.audit && Direct.plain(ok) && !Direct.plain(pending) &&
            !Direct.plain(foreign) && !Direct.plain(cancelled));
        post(ok,"A",service,()->post(ok,"D",service,()->{}));
        post(pending,"B",service,()->{});
        post(foreign,"C",service,()->{});
        eq(foreign.requests==1 && events.isEmpty() && queue.size()==2);
        pending.complete(null);
        drain();
        eq(events.equals(List.of("jobA","listenerA","jobC","listenerC","jobB","listenerB","jobD","listenerD")));
        post(ok,"E",service,()->{throw new IllegalArgumentException();});
        post(ok,"F",service,()->{throw new CompletionException(new IOExceptionMarker());});
        post(cancelled,"G",service,()->{});
        post(CompletableFuture.failedFuture(new IllegalStateException()),"H",service,()->{});
        post(ok,"I",x->{throw new RejectedExecutionException();},()->{});
        drain();
        eq(events.size()==15);
        System.out.println(String.join(",",events));
    }
    static class IOExceptionMarker extends RuntimeException {}
}
