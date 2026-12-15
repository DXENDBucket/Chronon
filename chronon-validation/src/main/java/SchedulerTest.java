import dev.chronon.api.schedule.TickScheduler;
import dev.chronon.api.schedule.TickScheduler.*;
import java.util.*;
import java.util.concurrent.atomic.AtomicReference;
import static dev.chronon.api.schedule.TickScheduler.SLEEP;

public final class SchedulerTest {
    static void check(boolean ok) { if(!ok) throw new AssertionError(); }
    static void rejects(Class<? extends RuntimeException> expected, Runnable action) {
        try { action.run(); }
        catch (RuntimeException e) {
            if (!expected.isInstance(e)) throw e;
            return;
        }
        throw new AssertionError("expected "+expected);
    }

    static void graph() {
        try (var clock=new TickScheduler(40); var other=new TickScheduler()) {
            var power=clock.signal();
            var inventory=clock.signal();
            var output=clock.signal();
            var log=new ArrayList<String>();
            var a=clock.register(t->{log.add("a"+t); output.changed(); return t+3;},power,inventory);
            var b=clock.register(t->{log.add("b"+t); return SLEEP;},output,power);
            var c=clock.register(t->{log.add("c"+t); return SLEEP;},output);
            check(clock.flush()==3 && clock.pendingCount()==1 && clock.nextDeadline()==43);
            check(clock.step()==0 && clock.now()==41);
            inventory.changed();
            power.changed();
            inventory.changed();
            check(clock.pendingCount()==2 && clock.nextDeadline()==41);
            check(clock.flush()==3 && clock.nextDeadline()==44);
            output.changed();
            check(clock.step()==2);
            b.close();
            b.close();
            rejects(IllegalStateException.class,b::wake);
            check(clock.step()==0 && clock.step()==0);
            // A signal coincident with the timer produces exactly one evaluation.
            power.changed();
            check(clock.step()==2);
            check(log.equals(List.of("a40","b40","c40","a41","b41","c41","b41","c41","a44","c44")));
            rejects(IllegalArgumentException.class,()->clock.register(t->SLEEP,other.signal()));
            check(clock.registeredCount()==2);
            a.close();
            c.close();
            power.changed();
            output.changed();
            check(clock.step()==0 && clock.registeredCount()==0 && clock.nextDeadline()==SLEEP);
            Handle[] batch = new Handle[2];
            batch[0]=clock.register(t->{batch[0].close();batch[1].close();return t+1;});
            batch[1]=clock.register(t->{throw new AssertionError("ran cancelled task");});
            check(clock.step()==1 && clock.registeredCount()==0 && clock.pendingCount()==0);
        }
    }

    static void failures() throws Exception {
        try(var clock=new TickScheduler()) {
            var x=clock.signal();
            clock.register(t->SLEEP,x);
            clock.register(t->{x.changed();return SLEEP;});
            rejects(IllegalStateException.class,clock::step);
            rejects(IllegalStateException.class,clock::step);
        }
        try(var clock=new TickScheduler()) {
            clock.register(t->{clock.flush();return SLEEP;});
            rejects(IllegalStateException.class,clock::flush);
        }
        try(var clock=new TickScheduler()) {
            clock.register(t->t);
            rejects(IllegalArgumentException.class,clock::step);
            rejects(IllegalStateException.class,clock::flush);
        }
        try(var clock=new TickScheduler()) {
            int[] calls={0};
            clock.register(t->{calls[0]++;throw new UnsupportedOperationException();});
            rejects(UnsupportedOperationException.class,clock::step);
            rejects(IllegalStateException.class,clock::step);
            check(calls[0]==1);
        }
        var clock = new TickScheduler();
        var signal=clock.signal();
        var h=clock.register(t->SLEEP,signal);
        var error=new AtomicReference<Throwable>();
        var thread = new Thread(()->{
            try {
                rejects(IllegalStateException.class,clock::step);
                rejects(IllegalStateException.class,signal::changed);
                rejects(IllegalStateException.class,h::wake);
                rejects(IllegalStateException.class,h::close);
            } catch(Throwable e) { error.set(e); }
        });
        thread.start();
        thread.join();
        check(error.get()==null && clock.step()==1);
        clock.close();
        clock.close();
        rejects(IllegalStateException.class,signal::changed);
        rejects(IllegalStateException.class,clock::step);
        rejects(IllegalArgumentException.class,()->new TickScheduler(-1));
        try(var end=new TickScheduler(SLEEP-1)) {
            rejects(ArithmeticException.class,end::step);
        }
    }

    static void random() {
        final int n=256;
        var random=new Random(20261215);
        int events=0;
        try (var clock=new TickScheduler()) {
            Handle[] jobs=new Handle[n];
            Signal[] channels=new Signal[16];
            Arrays.setAll(channels,i->clock.signal());
            long[] expected=new long[n];
            int[] actual=new int[n];
            int[] count={0};
            for(int i=0;i<n;i++) {
                int id=i;
                jobs[i]=clock.register(t->{
                    actual[count[0]++]=id;
                    return deadline(id,t);
                },channels[i%16]);
            }
            for(int t=0;t<10000;t++) {
                int channel=random.nextInt(16);
                channels[channel].changed();
                for(int i=channel;i<n;i+=16) if(jobs[i]!=null) expected[i]=t;
                for(int k=0;k<8;k++) {
                    int id=random.nextInt(n);
                    if(jobs[id]!=null) {
                        if(t%64==0 && k==0) {
                            jobs[id].close();
                            jobs[id]=null;
                            expected[id]=SLEEP;
                        } else {
                            jobs[id].wake();
                            expected[id]=t;
                        }
                    }
                }
                count[0]=0;
                check(clock.step()==count[0]);
                int pos=0, timers=0;
                long nearest=SLEEP;
                for(int id=0;id<n;id++) {
                    if(expected[id]==t) {
                        check(actual[pos++]==id);
                        expected[id]=deadline(id,t);
                    }
                    if(expected[id]!=SLEEP) timers++;
                    nearest=Math.min(expected[id],nearest);
                }
                check(count[0]==pos && clock.pendingCount()==timers && clock.nextDeadline()==nearest);
                events+=pos;
            }
        }
        System.out.println("10000 clock steps, "+events+" ordered callbacks, no deadline or queue mismatch");
    }

    static long deadline(int id,long t) {
        long d=(id*23L+t*17L)%37;
        return d==0?SLEEP:t+d;
    }

    public static void main(String[] args) throws Exception {
        graph();
        failures();
        random();
    }
}
