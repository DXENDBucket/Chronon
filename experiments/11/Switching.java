import dev.chronon.api.schedule.TickScheduler;
import java.util.Arrays;
import java.util.Random;

import static dev.chronon.api.schedule.TickScheduler.SLEEP;

/** Single-threaded opt-in group. All input for one boundary is known before dispatch. */
final class Switching {
    enum Policy { SCAN, BITMAP, EAGER, HOLD8, WAIT8, MIRROR }
    static final int CANCEL=-2;

    static final class Frame {
        final int[] ids;
        final int[] commands;
        final int timers;
        Frame(int capacity, int timers) {
            this.timers=timers;
            ids=new int[capacity];
            commands=new int[capacity];
        }
    }

    // Each group of 16 is reused only after 128 ticks. The timer trace is phase-independent.
    static Frame[] inputs(int n, int dense) {
        int[] order=new int[n];
        Random random=new Random(20261216L+n);
        for (int i=0;i<n;i++) {
            int j=random.nextInt(i+1);
            order[i]=order[j];
            order[j]=i;
        }
        Frame[] frames=new Frame[128];
        for (int t=0;t<128;t++) {
            Frame f=frames[t]=new Frame(20+dense,20);
            for (int j=0;j<16;j++) {
                f.ids[j]=order[n-2048+t*16+j];
                f.commands[j]=(j%2==0 ? 8 : 70);
            }
            for (int j=0;j<4;j++) {
                f.ids[16+j]=order[n-2048+((t+125)%128)*16+j];
                f.commands[16+j]=CANCEL;
            }
            System.arraycopy(order,0,f.ids,20,dense);
        }
        return frames;
    }

    final Policy policy;
    final TickScheduler clock;
    final TickScheduler.SignalBatch batch;
    final TickScheduler.Handle[] handles;
    final long[] due;
    final int[] input, value;
    final int[] trace;
    boolean event, mute;
    long hash, tick, migration;
    int calls, completed, cancelled, age=8, streak, maintenance;

    Switching(Policy policy, int n, boolean record) {
        this.policy=policy;
        due=new long[n];
        Arrays.fill(due,SLEEP);
        input=new int[n];
        value=new int[n];
        trace=record ? new int[n] : null;
        if (policy==Policy.SCAN) {
            clock=null;
            handles=null;
            batch=null;
            return;
        }
        event=policy==Policy.BITMAP;
        clock=new TickScheduler(0,TickScheduler.QueueMode.BITMAP);
        TickScheduler.Signal[] signals=new TickScheduler.Signal[n];
        handles=new TickScheduler.Handle[n];
        for (int i=0;i<n;i++) {
            final int id=i;
            signals[i]=clock.signal();
            handles[i]=clock.register(now -> {
                if (mute) return SLEEP;
                if (event && (input[id]!=0 || due[id]==now)) execute(id);
                return due[id];
            },signals[i]);
        }
        batch=clock.signalBatch(signals);
        if (clock.flush()!=n) throw new AssertionError("initialization");
    }

    // Encoded input 0 means no write, 1 means touch and -1 means cancel.
    // A cancellation at the boundary takes precedence over completion.
    // A regular update preserves an unrelated reservation.
    void execute(int id) {
        int command=input[id]-1;
        input[id]=0;
        if (command==CANCEL) {
            if (due[id]!=SLEEP) cancelled++;
            due[id]=SLEEP;
        } else {
            if (due[id]==tick) {
                completed++;
                due[id]=SLEEP;
                value[id]+=256;
            }
            if (command>0) due[id]=tick+command;
            if (command>=0) value[id]++;
        }
        if (trace!=null) trace[calls]=id;
        calls++;
        hash=31*hash+id;
    }

    boolean choose(boolean sparse) {
        return switch (policy) {
            case SCAN -> false;
            case BITMAP -> true;
            case EAGER, MIRROR -> sparse;
            case HOLD8 -> age>=8 ? sparse : event;
            case WAIT8 -> {
                streak=sparse ? streak+1 : 0;
                yield streak>=8;
            }
        };
    }

    // Only at a boundary. Wake all reservations and either erase or restore
    // the derived deadlines without delivering any business callbacks.
    void reconcile(boolean target) {
        long before=System.nanoTime();
        mute=!target;
        for (int i=0;i<due.length;i++) if (due[i]!=SLEEP) handles[i].wake();
        if (!target) maintenance+=clock.flush();
        // On entry flush as part of step, coalescing due-now and external writes.
        mute=false;
        migration=System.nanoTime()-before;
    }

    void step(Frame f, int count, boolean sparse) {
        calls=completed=cancelled=maintenance=0;
        hash=1;
        migration=0;
        boolean target=choose(sparse);
        if (target!=event) {
            if (policy!=Policy.MIRROR) reconcile(target);
            event=target;
            age=0;
        }
        age++;
        for (int i=0;i<count;i++) input[f.ids[i]]=f.commands[i]+1;
        if (event) {
            batch.changed(f.ids,0,count);
            maintenance+=clock.step()-calls;
        } else {
            for (int i=0;i<due.length;i++) if (input[i]!=0 || due[i]==tick) execute(i);
            if (clock!=null) {
                if (policy==Policy.MIRROR) batch.changed(f.ids,0,f.timers);
                maintenance+=clock.step();
            }
        }
        tick++;
    }
}
