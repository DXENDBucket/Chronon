package chronon.live;

import java.util.*;
import java.util.concurrent.*;
import java.util.function.BiConsumer;

public final class RetryTest {
    static List<String> trace(int test,boolean enabled) {
        var q=new ArrayDeque<Runnable>();
        var events=new ArrayList<String>();
        CompletableFuture<Void> f=test==5?new CompletableFuture<Void>(){}:new CompletableFuture<>();
        if(test==3)f.cancel(false);
        else if(test!=2)f.complete(null);
        BiConsumer<Void,Throwable> log=(ok,ex)->{
            events.add(ex==null?"ok":ex.getClass().getName()+"/"+ex.getCause().getClass().getName());
            if(test==7)throw new IllegalStateException();
        };
        Executor queue=r->{if(test==4)throw new RejectedExecutionException();q.add(r);};
        q.add(()->events.add("first"));
        boolean fast=Retry.submit(f,()->{
            events.add("run");
            if(test==1)throw new IllegalArgumentException();
            if(test==8)throw new CompletionException(new IllegalAccessError());
            if(test==9)Retry.submit(f,()->events.add("again"),queue,log,enabled);
        },queue,log,enabled);
        if(fast!=(enabled && test!=2 && test!=3 && test!=5))throw new AssertionError("guard "+test);
        q.add(()->events.add("second"));
        if(test==2)f.complete(null);
        if(test==6)f.obtrudeException(new IllegalStateException());
        while(!q.isEmpty())q.remove().run();
        return events;
    }
    public static void main(String[] args) {
        for(int i=0;i<10;i++) {
            var baseline=trace(i,false);
            var candidate=trace(i,true);
            if(!candidate.equals(baseline))throw new AssertionError(i+" "+baseline+" != "+candidate);
            System.out.println(i+" "+candidate);
        }
    }
}
