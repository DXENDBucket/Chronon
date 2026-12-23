package chronon.live;

import java.util.concurrent.*;
import java.util.function.BiConsumer;

/** For one private thenRunAsync(...).whenComplete(log) chain with a discarded result. */
public final class Retry implements Runnable, CompletableFuture.AsynchronousCompletionTask {
    private final CompletableFuture<Void> source;
    private final Runnable action;
    private final BiConsumer<Void,Throwable> log;

    private Retry(CompletableFuture<Void> source,Runnable action,BiConsumer<Void,Throwable> log) {
        this.source=source;this.action=action;this.log=log;
    }
    public static boolean submit(CompletableFuture<Void> source,Runnable action,Executor queue,
                                 BiConsumer<Void,Throwable> log,boolean enable) {
        if(!enable || source.getClass()!=CompletableFuture.class || !source.isDone() ||
                source.isCompletedExceptionally()) {
            source.thenRunAsync(action,queue).whenComplete(log);
            return false;
        }
        Retry item=new Retry(source,action,log);
        try { queue.execute(item); }
        catch(Throwable problem) { item.failure(problem); }
        return true;
    }
    private void failure(Throwable problem) {
        Throwable wrapped=problem instanceof CompletionException?problem:new CompletionException(problem);
        CompletableFuture.<Void>failedFuture(wrapped).whenComplete(log);
    }
    public void run() {
        if(source.isCompletedExceptionally()) {
            source.thenRun(action).whenComplete(log);
            return;
        }
        try { action.run(); }
        catch(Throwable problem) { failure(problem);return; }
        // This particular observer has an empty success branch, verified on the pinned server.
        try { log.accept(null,null); }
        catch(Throwable ignored) { /* the original dependent stage is private and discarded */ }
    }
}
