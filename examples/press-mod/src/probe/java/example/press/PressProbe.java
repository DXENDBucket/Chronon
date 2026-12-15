package example.press;

import com.sun.management.ThreadMXBean;
import dev.chronon.api.schedule.TickScheduler;
import java.io.*;
import java.lang.management.ManagementFactory;
import java.nio.file.*;
import java.util.*;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.event.tick.ServerTickEvent;

/** Isolated server runner only. Checks every machine outside the timed sections. */
@EventBusSubscriber(modid="chronon_press_example")
public final class PressProbe {
    private static final int N=100_000, WARM=64, SAMPLES=128, LENGTH=WARM+SAMPLES+8;
    private static final int[] RATES={0,10,100,500,1000,5000,N,N};
    private static final int[] DENSITIES={100,250,500,750,1000,1250,1500,2000,3000,4000,6000,10000,25000,50000,N};
    private static final boolean DENSITY=Boolean.getBoolean("chronon.density");
    private static final int PERIOD=32, BLOCK=8*PERIOD;
    private static final int END=DENSITY?DENSITIES.length*BLOCK:RATES.length*LENGTH;
    private static final int[] shuffled=new int[N];
    private static final String[] ORDERS={"pbm","pmb","bpm","bmp","mpb","mbp"};
    private static final ThreadMXBean CPU=(ThreadMXBean)ManagementFactory.getThreadMXBean();
    private static final int PAIR=Integer.getInteger("chronon.pressProbe",0);
    private static final List<String> rows=new ArrayList<>();
    private static final class Simulation {
        final TickScheduler clock;
        final TimedPress[] presses=new TimedPress[N];
        Simulation(TickScheduler.QueueMode mode) {
            clock=new TickScheduler(0,mode);
            for (int i=0;i<N;i++) presses[i]=new TimedPress(clock);
        }
    }
    private static Simulation bucket, bitmap;
    private static Poll[] baseline;
    private static int age, tick;
    private static long inserted;

    private static void check(boolean ok) { if (!ok) throw new AssertionError("at tick "+tick); }

    private static void lifecycle() {
        try (var c=new TickScheduler()) {
            var p=new TimedPress(c);
            p.insert();
            p.insert();
            c.step();
            c.step();
            c.step();
            p.setPowered(false);
            var saved=p.snapshot();
            check(saved.equals(new TimedPress.State(2,0,5,false)));
            p.close();
            check(c.registeredCount()==0);
            for (int i=0;i<100;i++) check(c.step()==0);
            try (var q=new TimedPress(c,saved)) {
                var outputs=new ArrayList<Long>();
                var observer=c.register(t->{ outputs.add(q.produced()); return TickScheduler.SLEEP; },q.completed);
                check(c.step()==2 && c.pendingCount()==0);
                q.setPowered(true);
                q.setPowered(false);
                q.setPowered(true);
                long start=c.now();
                check(c.step()==1 && c.nextDeadline()==start+5);
                for (int i=0;i<4;i++) check(c.step()==0);
                q.insert(); // coincident with a deadline
                check(q.snapshot().equals(new TimedPress.State(2,1,8,true)));
                check(c.step()==0);
                for (int i=0;i<16;i++) c.step();
                check(outputs.equals(List.of(0L,1L,2L,3L)) && c.pendingCount()==0);
                observer.close();
                q.insert();
                c.flush();
            }
            check(c.pendingCount()==0 && c.registeredCount()==0);
        }
        System.out.println("CHRONON lifecycle OK");
    }

    private static final class Poll {
        int queued, left=8;
        long produced;
        boolean powered=true;
        void advance() {
            if (powered && queued>0 && --left==0) {
                queued--;
                produced++;
                left=8;
            }
        }
    }

    private record Sample(long ns,long cpu,long bytes,int calls) {
        String csv() { return ns+","+cpu+","+bytes+","+calls; }
    }

    private static Sample measure(char mode,boolean setup,int start,int n,boolean shuffle) {
        long bytes=CPU.getCurrentThreadAllocatedBytes(), cpu=CPU.getCurrentThreadCpuTime();
        long time=System.nanoTime();
        int calls;
        if (mode!='p') {
            if (setup) {
                if (mode=='b') bucket=new Simulation(TickScheduler.QueueMode.BUCKETS);
                else bitmap=new Simulation(TickScheduler.QueueMode.BITMAP);
                calls=(mode=='b'?bucket:bitmap).clock.flush();
            } else {
                var sim=mode=='b'?bucket:bitmap;
                for (int i=0;i<n;i++) sim.presses[shuffle?shuffled[i]:start+i].insert();
                calls=sim.clock.step();
            }
        } else {
            if (setup) {
                baseline=new Poll[N];
                for (int i=0;i<N;i++) baseline[i]=new Poll();
                calls=0;
            } else {
                for (Poll p:baseline) p.advance();
                for (int i=0;i<n;i++) baseline[shuffle?shuffled[i]:start+i].queued++;
                calls=N;
            }
        }
        time=System.nanoTime()-time;
        cpu=CPU.getCurrentThreadCpuTime()-cpu;
        bytes=CPU.getCurrentThreadAllocatedBytes()-bytes;
        return new Sample(time,cpu,bytes,calls);
    }

    private static void compare(boolean setup) {
        int offset, rate, n, start, rotation;
        boolean shuffle;
        if (DENSITY) {
            int block=tick/BLOCK;
            offset=tick%BLOCK;
            rate=setup?0:DENSITIES[PAIR%2==1?block:DENSITIES.length-1-block];
            n=offset%PERIOD==0?rate:0;
            start=0;
            shuffle=true;
            // Every measured peak sees all six orders in each JVM.
            rotation=offset/PERIOD+offset%PERIOD;
        } else {
            offset=tick%LENGTH;
            rate=setup?0:RATES[tick/LENGTH];
            n=(offset>=WARM+SAMPLES || (rate==N && offset%32!=0)) ? 0 : rate;
            start=(offset*rate)%N;
            shuffle=tick/LENGTH==RATES.length-1;
            rotation=tick;
        }
        String order=ORDERS[(rotation+PAIR-1)%ORDERS.length];
        Sample[] samples=new Sample[3];
        for (int i=0;i<3;i++) {
            char mode=order.charAt(i);
            samples["pbm".indexOf(mode)]=measure(mode,setup,start,n,shuffle);
        }
        check(samples[1].calls()==samples[2].calls());
        inserted+=n;
        int live=0;
        long next=TickScheduler.SLEEP, total=0;
        for (int i=0;i<N;i++) {
            var p=baseline[i];
            if (!bucket.presses[i].matches(tick,p.queued,p.produced,p.left,p.powered))
                throw new AssertionError("bucket mismatch at "+tick+" press "+i);
            if (!bitmap.presses[i].matches(tick,p.queued,p.produced,p.left,p.powered))
                throw new AssertionError("bitmap mismatch at "+tick+" press "+i);
            if (p.queued!=0) {
                check(p.queued==1);
                live++;
                next=Math.min(next,tick+p.left);
            }
            total+=p.produced;
        }
        check(total+live==inserted && next>tick);
        for (var clock:List.of(bucket.clock,bitmap.clock)) {
            check(clock.registeredCount()==N && clock.pendingCount()==live
                  && clock.nextDeadline()==next && clock.now()==(setup?0:tick+1));
        }
        var rt=Runtime.getRuntime();
        String stage=setup?"setup":offset<WARM?"warm":DENSITY || offset<WARM+SAMPLES?"run":"drain";
        rows.add(stage+","+rate+","+offset+","+order+","+shuffle+","+n+","+total+","+live+","+next+","
                +samples[0].csv()+","+samples[1].csv()+","+samples[2].csv()+","+(rt.totalMemory()-rt.freeMemory()));
    }

    @SubscribeEvent public static void tick(ServerTickEvent.Post e) {
        if (PAIR<=0 || ++age<60 || tick>=END) return;
        if (age==60) {
            lifecycle();
            check(CPU.isThreadCpuTimeEnabled() && CPU.isThreadAllocatedMemoryEnabled());
            var rng=new Random(20261216);
            for (int i=0;i<N;i++) {
                int j=rng.nextInt(i+1);
                shuffled[i]=shuffled[j];
                shuffled[j]=i;
            }
            rows.add("stage,rate,offset,order,shuffle,inserted,total,pending,next,poll_ns,poll_cpu_ns,poll_B,poll_calls,bucket_ns,bucket_cpu_ns,bucket_B,bucket_calls,bitmap_ns,bitmap_cpu_ns,bitmap_B,bitmap_calls,used_B");
            compare(true);
            e.getServer().tickRateManager().requestGameToSprint(10000);
        }
        compare(false);
        if (++tick==END) {
            check(bucket.clock.pendingCount()==0 && bitmap.clock.pendingCount()==0);
            bucket.clock.close();
            bitmap.clock.close();
            try { Files.write(Path.of("paired.csv"),rows); }
            catch (IOException error) { throw new UncheckedIOException(error); }
            e.getServer().halt(false);
        }
    }
}
