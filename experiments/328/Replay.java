import chronon.live.Bridge;
import com.sun.management.ThreadMXBean;
import java.lang.invoke.*;
import java.lang.management.ManagementFactory;
import java.util.ArrayDeque;
import java.util.concurrent.CompletableFuture;
import java.util.function.Function;

/** Drive the same aqe factory and bpj.ask from the staged game jars. */
public final class Replay {
    static final ArrayDeque<Runnable> fifo=new ArrayDeque<>();
    static final bpj<Runnable> port=bpj.a("main",fifo::add);
    static final bpj<Runnable> other=bpj.a("other",fifo::add);
    static final boolean enabled=Boolean.getBoolean("direct328");
    static int seen;
    static void check(boolean ok){if(!ok)throw new AssertionError();}
    static void next(boolean direct) {
        var task=fifo.remove();
        check((task instanceof Bridge.Direct)==direct);
        task.run();
    }
    static final MethodHandle field;
    static {
        try {
            var lookup=MethodHandles.privateLookupIn(aqe.a.class,MethodHandles.lookup());
            field=lookup.findGetter(aqe.a.class,"a",Function.class);
        } catch(Exception ex){throw new ExceptionInInitializerError(ex);}
    }
    @SuppressWarnings("unchecked")
    static Function<bpj<azs>,Runnable> task(Runnable body) {
        try {return (Function<bpj<azs>,Runnable>)field.invokeExact(aqe.a(body,12L,()->33));}
        catch(Throwable e){throw new AssertionError(e);}
    }
    static void edges() {
        var events=new StringBuilder();
        var fn=task(()->events.append('x'));
        var first=port.b(fn);
        var second=port.b(fn);
        check(first!=second && !first.isDone() && !second.isDone() && fifo.size()==2);
        var joined=CompletableFuture.allOf(first,second);
        joined.thenRun(()->events.append('y'));
        next(enabled);
        check(first.join()==azs.a && !joined.isDone());
        next(enabled);
        check(joined.isDone() && second.join()==azs.a && events.toString().equals("xxy"));
        var cancel=port.b(fn);
        check(cancel.cancel(false));next(enabled);
        check(cancel.isCancelled() && events.toString().equals("xxyx"));
        var otherResult=other.b(fn);
        next(false);check(otherResult.join()==azs.a && events.toString().equals("xxyxx"));
        var fail=new IllegalStateException("body");
        var bad=port.b(task(()->{throw fail;}));
        try {next(enabled);throw new AssertionError();}
        catch(IllegalStateException e){check(e==fail && !bad.isDone());}
        CompletableFuture<String> custom=port.b(reply->()->reply.a("other"));
        next(false);check(custom.join().equals("other"));
        Function<bpj<String>,Runnable> rejected=reply->{throw fail;};
        try {port.b(rejected);throw new AssertionError();}
        catch(IllegalStateException e){check(e==fail && fifo.isEmpty());}
        var nested=port.b(task(()->{events.append('u');port.b(fn);events.append('v');}));
        next(enabled);check(nested.isDone() && fifo.size()==1);
        next(enabled);check(events.toString().equals("xxyxxuvx"));
        System.out.println("enabled="+enabled+" separate order cancel fallback throw custom reject nested OK");
    }
    static void measure(int n) {
        var bean=(ThreadMXBean)ManagementFactory.getThreadMXBean();
        long tid=Thread.currentThread().threadId();
        Runnable body=()->seen++;
        int before=seen;
        long started=bean.getThreadAllocatedBytes(tid);
        for(int i=0;i<n;i++){
            var result=port.b(task(body));
            next(enabled);
            check(result.join()==azs.a);
        }
        long bytes=bean.getThreadAllocatedBytes(tid)-started;
        check(seen-before==n && fifo.isEmpty());
        System.out.println("n="+n+" bytes="+bytes+" B/op="+(double)bytes/n);
    }
    public static void main(String[] args){
        Bridge.bind(port,fifo);
        edges();
        measure(100000);
        for(int i=0;i<3;i++)measure(250000);
    }
}
