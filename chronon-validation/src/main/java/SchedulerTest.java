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

    static void wheelBoundaries(QueueMode mode) {
        long start = SLEEP - 194;
        try (var clock = new TickScheduler(start,mode)) {
            var log = new ArrayList<Integer>();
            var jobs = new Handle[12];
            int[] delays = {64,63,1,64,128,65,63,64,128,192,65,64};
            for (int i=0;i<jobs.length;i++) {
                int id=i;
                jobs[i]=clock.register(t->{
                    if (t==start) return start+delays[id];
                    log.add(id);
                    if (id==0) {
                        jobs[3].close();
                        jobs[9].wake();
                    }
                    return SLEEP;
                });
            }
            check(clock.step()==12 && clock.nextDeadline()==start+1);
            check(clock.step()==1 && clock.nextDeadline()==start+63);
            jobs[6].close();
            while (clock.now()<start+64) clock.step();
            check(clock.nextDeadline()==clock.now());
            // Mix heap timers with out-of-order notifications at the same deadline.
            for (int id:new int[]{10,2,8,4,5,4}) jobs[id].wake();
            check(clock.pendingCount()==10);
            check(clock.step()==9);
            check(log.equals(List.of(2,1,0,2,4,5,7,8,9,10,11)));
            check(clock.pendingCount()==0 && clock.nextDeadline()==SLEEP);
        }
    }

    // A full rank table can be resized or compacted while the ready bitmap
    // and both timer structures contain jobs. New jobs must still sort last.
    static void rebuild(boolean compact) {
        final int n=8192;
        try (var c=new TickScheduler(0,QueueMode.BITMAP)) {
            var jobs=new Handle[n];
            var seen=new ArrayList<Integer>();
            for (int id=0;id<n;id++) {
                int i=id;
                jobs[id]=c.register(t->{
                    if (t==0) return i==63?64:i==64?2:SLEEP;
                    seen.add(i);
                    if (i==0) {
                        jobs[4096].close();
                        jobs[4097].wake();
                        jobs[4097].wake();
                    }
                    return SLEEP;
                });
            }
            check(c.step()==n);
            if (compact) {
                for (int i=65;i<4095;i++) jobs[i].close();
                for (int i=4098;i<8191;i++) jobs[i].close();
            }
            for (int i:new int[]{0,n-1,4096,4095,62,1}) jobs[i].wake();
            var last=c.register(t->{seen.add(n);return SLEEP;});
            check(c.pendingCount()==9 && c.nextDeadline()==1);
            jobs[62].close();
            check(c.step()==6);
            check(seen.equals(List.of(0,1,4095,4097,8191,8192)));
            check(c.pendingCount()==2 && c.nextDeadline()==2 && c.step()==1);
            check(c.nextDeadline()==64);
            while (c.now()<=64) c.step();
            check(seen.equals(List.of(0,1,4095,4097,8191,8192,64,63)));
            last.close();
            // Remove both bucket ends. Only middle entries remain ready.
            jobs[0].wake();
            jobs[n-1].wake();
            jobs[4095].wake();
            jobs[0].close();
            jobs[n-1].close();
            check(c.pendingCount()==1 && c.nextDeadline()==c.now());
            check(c.flush()==1 && c.nextDeadline()==SLEEP);
        }
    }

    static void churn() {
        // The rank of a reloaded machine must follow every surviving machine.
        // Compare the whole trace with the heap, including synchronous fan-out.
        try (var a=new TickScheduler(0,QueueMode.HEAP);
             var b=new TickScheduler(0,QueueMode.BITMAP)) {
            var rng=new Random(701);
            int n=1024;
            Handle[][] jobs=new Handle[2][n];
            int[][] trace=new int[2][n];
            int[] count=new int[2];
            int[] order=new int[n];
            int calls=0;
            for (int t=0;t<3000;t++) {
                if (t!=0) {
                    for (int i=0;i<128;i++) {
                        int slot=rng.nextInt(n);
                        for (var side:jobs) side[slot].wake();
                    }
                }
                for (int i=0;i<(t==0?n:12);i++) {
                    int slot=t==0?i:rng.nextInt(n);
                    order[slot]=t*n+i;
                    for (int j=0;j<2;j++) {
                        int side=j;
                        if (jobs[side][slot]!=null) jobs[side][slot].close();
                        jobs[side][slot]=(side==0?a:b).register(now->{
                            trace[side][count[side]++]=slot;
                            int other=(int)((slot*97L+now*13)%n);
                            if (order[other]>order[slot]) jobs[side][other].wake();
                            return deadline(slot,now,131);
                        });
                    }
                }
                count[0]=count[1]=0;
                check(a.step()==b.step() && count[0]==count[1]);
                for (int i=0;i<count[0];i++) check(trace[0][i]==trace[1][i]);
                check(a.pendingCount()==b.pendingCount() && a.nextDeadline()==b.nextDeadline());
                calls+=count[0];
            }
            System.out.println("3000 churn steps, "+calls+" callbacks in identical order");
        }
    }

    static void random(QueueMode mode, int span) {
        final int n=256;
        var random=new Random(20261215);
        int events=0;
        try (var clock=new TickScheduler(0,mode)) {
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
                    return deadline(id,t,span);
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
                        expected[id]=deadline(id,t,span);
                    }
                    if(expected[id]!=SLEEP) timers++;
                    nearest=Math.min(expected[id],nearest);
                }
                check(count[0]==pos && clock.pendingCount()==timers && clock.nextDeadline()==nearest);
                events+=pos;
            }
        }
        System.out.println(mode+" span="+span+" 10000 clock steps, "+events+" ordered callbacks, no deadline or queue mismatch");
    }

    static long deadline(int id,long t,int span) {
        long d=(id*23L+t*17L)%span;
        return d==0?SLEEP:t+d;
    }

    static void batches(QueueMode mode) throws Exception {
        try (var clock=new TickScheduler(0,mode); var other=new TickScheduler()) {
            Signal[] table=new Signal[4097];
            Arrays.setAll(table,i->clock.signal());
            var batch=clock.signalBatch(table);
            var out=new ArrayList<Integer>();
            var a=clock.register(t->{out.add(1);return t+128;},table[63],table[4096]);
            clock.register(t->{out.add(2);return t+7;},table[64],table[63]);
            clock.register(t->{out.add(3);return SLEEP;},table[0]);
            var b=clock.register(t->{
                rejects(IllegalStateException.class,()->batch.changed(new int[]{0}));
                return SLEEP;
            });
            check(clock.step()==4);
            out.clear();
            rejects(IllegalArgumentException.class,()->clock.signalBatch(table[0],other.signal()));
            rejects(IndexOutOfBoundsException.class,()->batch.changed(new int[]{0,4097}));
            rejects(IndexOutOfBoundsException.class,()->batch.changed(new int[]{0,-1}));
            rejects(IndexOutOfBoundsException.class,()->batch.changed(new int[0],0,1));
            check(clock.nextDeadline()==7 && clock.pendingCount()==2);
            var failure=new AtomicReference<Throwable>();
            var thread=new Thread(()->{
                try { rejects(IllegalStateException.class,()->batch.changed(new int[]{0})); }
                catch (Throwable e) { failure.set(e); }
            });
            thread.start();
            thread.join();
            check(failure.get()==null);
            table[0]=other.signal(); // binding is a snapshot
            batch.changed(new int[]{-1,0,64,64,4096,-1},1,4);
            check(clock.flush()==3 && out.equals(List.of(1,2,3)));
            out.clear();
            int[] dense=new int[200];
            Arrays.fill(dense,4096);
            dense[0]=63;
            dense[1]=0;
            batch.changed(dense);
            a.close();
            check(clock.step()==2 && out.equals(List.of(2,3)));
            batch.changed(new int[0]);
            Arrays.fill(dense,4096);
            batch.changed(dense);
            check(clock.step()==0);
            clock.register(t->{out.add(4);return SLEEP;},table[4096]);
            clock.step();
            batch.changed(dense);
            check(clock.step()==1 && out.equals(List.of(2,3,4,4)));
            b.close();
        }
    }

    public static void main(String[] args) throws Exception {
        graph();
        failures();
        rebuild(true);
        rebuild(false);
        churn();
        for (var mode:QueueMode.values()) {
            batches(mode);
            wheelBoundaries(mode);
            random(mode,37);
            random(mode,193);
        }
    }
}
