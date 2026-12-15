package example.press;

import dev.chronon.api.schedule.TickScheduler;
import java.util.*;

/** Differential simulation of a caller that may observe or cancel an operation.
 * Only accepted, unobserved stretches are submitted as a batch.
 */
public final class InputTrace {
    private static final int N=129;
    private final TickScheduler clock;
    private final TimedPress[] presses=new TimedPress[N];
    private final TickScheduler.Handle[] observers=new TickScheduler.Handle[N];
    private final List<Event> events=new ArrayList<>();
    private record Event(long at, int id, long count) {}
    private final boolean bulk;
    private TimedPress.Inputs inputs;
    private final int[] pending=new int[256];
    private int size;
    private long committed, cancelled, reads, outputs;

    private InputTrace(TickScheduler.QueueMode mode, boolean bulk) {
        this.bulk=bulk;
        clock=new TickScheduler(0,mode);
        for (int i=0;i<N;i++) bind(i,new TimedPress(clock));
        rebuild();
    }

    private void bind(int id,TimedPress press) {
        presses[id]=press;
        observers[id]=clock.register(t->{
            events.add(new Event(t,id,press.produced()));
            return TickScheduler.SLEEP;
        },press.completed);
    }

    private void rebuild() {
        if (bulk) inputs=new TimedPress.Inputs(clock,presses);
    }

    private void publish() {
        if (size>0) {
            inputs.insert(pending,0,size);
            size=0;
        }
    }

    private TimedPress.State read(int id) {
        publish();
        reads++;
        return presses[id].snapshot();
    }

    private void accept(int id) {
        if (bulk) {
            pending[size++]=id;
            if (size==pending.length) publish();
        } else presses[id].insert();
        committed++;
    }

    // A mock cancellable event reads the target before committing anything.
    private boolean request(int id) {
        var before=read(id);
        if (!before.powered() || before.queued()>=3) {
            cancelled++;
            return false;
        }
        accept(id);
        return true;
    }

    private void reload(int id) {
        var state=read(id);
        observers[id].close();
        presses[id].close();
        bind(id,new TimedPress(clock,state));
        rebuild();
    }

    private static void compare(InputTrace a,InputTrace b,int t) {
        a.publish();
        b.publish();
        int count=a.clock.flush();
        if (count!=b.clock.flush()) throw new AssertionError("flush "+t);
        long total=0;
        for (int id=0;id<N;id++) {
            var x=a.read(id);
            if (!x.equals(b.read(id))) throw new AssertionError("state "+t+"/"+id);
            total+=x.produced()+x.queued();
        }
        if (total!=a.committed || total!=b.committed || a.cancelled!=b.cancelled ||
            a.reads!=b.reads || !a.events.equals(b.events) ||
            a.clock.pendingCount()!=b.clock.pendingCount() ||
            a.clock.nextDeadline()!=b.clock.nextDeadline() ||
            a.clock.registeredCount()!=2*N || b.clock.registeredCount()!=2*N)
            throw new AssertionError("trace "+t);
        a.outputs+=a.events.size();
        a.events.clear();
        b.events.clear();
        if (a.clock.step()!=0 || b.clock.step()!=0) throw new AssertionError("late work "+t);
    }

    public static void main(String[] args) {
        for (var mode:TickScheduler.QueueMode.values()) {
            var a=new InputTrace(mode,false);
            var b=new InputTrace(mode,true);
            var rng=new Random(20261216);
            for (int t=0;t<4096;t++) {
                // Small hot set forces duplicates, full-size runs cross buffer boundaries.
                int n=t%193==0?521:rng.nextInt(24);
                for (int j=0;j<n;j++) {
                    int id=rng.nextInt(t%11==0?7:N);
                    a.accept(id);
                    b.accept(id);
                }
                for (int j=0;j<5;j++) {
                    int id=rng.nextInt(N);
                    if (a.request(id)!=b.request(id)) throw new AssertionError("decision "+t);
                }
                int id=rng.nextInt(N);
                if (!a.read(id).equals(b.read(id))) throw new AssertionError("same tick "+t);
                boolean on=rng.nextInt(5)!=0;
                a.presses[id].setPowered(on);
                b.presses[id].setPowered(on);
                if (t%17==0) {
                    a.reload(id);
                    b.reload(id);
                }
                compare(a,b,t);
            }
            for (int id=0;id<N;id++) {
                a.presses[id].setPowered(true);
                b.presses[id].setPowered(true);
            }
            int tick=4096;
            do {
                compare(a,b,tick++);
                if (tick>30000) throw new AssertionError("drain");
            } while (a.clock.pendingCount()!=0);
            for (int id=0;id<N;id++) if (a.read(id).queued()!=0) throw new AssertionError("lost wake");
            System.out.println(mode+" ticks="+tick+" accepted="+a.committed+" cancelled="+a.cancelled+
                    " reads="+a.reads+" orderedObserverCalls="+a.outputs+" pending=0");
            a.clock.close();
            b.clock.close();
        }
    }
}
