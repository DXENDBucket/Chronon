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

/** Isolated server runner only. Checks every machine outside both timed sections. */
@EventBusSubscriber(modid="chronon_press_example")
public final class PressProbe {
    private static final int N=100_000, WARM=64, SAMPLES=128, LENGTH=WARM+SAMPLES+8;
    private static final int[] RATES={0,10,100,500,1000,5000,N};
    private static final ThreadMXBean CPU=(ThreadMXBean)ManagementFactory.getThreadMXBean();
    private static final int PAIR=Integer.getInteger("chronon.pressProbe",0);
    private static final List<String> rows=new ArrayList<>();
    private static TickScheduler clock;
    private static TimedPress[] presses;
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

    private static Sample measure(boolean scheduled,boolean setup,int start,int n) {
        long bytes=CPU.getCurrentThreadAllocatedBytes(), cpu=CPU.getCurrentThreadCpuTime();
        long time=System.nanoTime();
        int calls;
        if (scheduled) {
            if (setup) {
                clock=new TickScheduler();
                presses=new TimedPress[N];
                for (int i=0;i<N;i++) presses[i]=new TimedPress(clock);
                calls=clock.flush();
            } else {
                for (int i=0;i<n;i++) presses[start+i].insert();
                calls=clock.step();
            }
        } else {
            if (setup) {
                baseline=new Poll[N];
                for (int i=0;i<N;i++) baseline[i]=new Poll();
                calls=0;
            } else {
                for (Poll p:baseline) p.advance();
                for (int i=0;i<n;i++) baseline[start+i].queued++;
                calls=N;
            }
        }
        time=System.nanoTime()-time;
        cpu=CPU.getCurrentThreadCpuTime()-cpu;
        bytes=CPU.getCurrentThreadAllocatedBytes()-bytes;
        return new Sample(time,cpu,bytes,calls);
    }

    private static void compare(boolean setup) {
        int offset=tick%LENGTH, rate=setup ? 0 : RATES[tick/LENGTH];
        int n=(offset>=WARM+SAMPLES || (rate==N && offset%32!=0)) ? 0 : rate;
        int start=(offset*rate)%N;
        boolean first=((tick+PAIR)&1)==0;
        Sample a=measure(!first,setup,start,n), b=measure(first,setup,start,n);
        Sample poll=first?a:b, event=first?b:a;
        inserted+=n;
        int live=0;
        long next=TickScheduler.SLEEP, total=0;
        for (int i=0;i<N;i++) {
            var p=baseline[i];
            if (!presses[i].matches(tick,p.queued,p.produced,p.left,p.powered))
                throw new AssertionError("state mismatch at "+tick+" press "+i);
            if (p.queued!=0) {
                check(p.queued==1);
                live++;
                next=Math.min(next,tick+p.left);
            }
            total+=p.produced;
        }
        check(total+live==inserted && clock.registeredCount()==N && clock.pendingCount()==live
              && clock.nextDeadline()==next && next>tick && clock.now()==(setup?0:tick+1));
        var rt=Runtime.getRuntime();
        String stage=setup?"setup":offset<WARM?"warm":offset<WARM+SAMPLES?"run":"drain";
        rows.add(stage+","+rate+","+offset+","+first+","+n+","+total+","+live+","+next+","
                +poll.csv()+","+event.csv()+","+(rt.totalMemory()-rt.freeMemory()));
    }

    @SubscribeEvent public static void tick(ServerTickEvent.Post e) {
        if (PAIR<=0 || ++age<60 || tick>=RATES.length*LENGTH) return;
        if (age==60) {
            lifecycle();
            check(CPU.isThreadCpuTimeEnabled() && CPU.isThreadAllocatedMemoryEnabled());
            rows.add("stage,rate,offset,poll_first,inserted,total,pending,next,poll_ns,poll_cpu_ns,poll_B,poll_calls,event_ns,event_cpu_ns,event_B,event_calls,heap_B");
            compare(true);
            e.getServer().tickRateManager().requestGameToSprint(10000);
        }
        compare(false);
        if (++tick==RATES.length*LENGTH) {
            check(clock.pendingCount()==0);
            clock.close();
            try { Files.write(Path.of("paired.csv"),rows); }
            catch (IOException error) { throw new UncheckedIOException(error); }
            e.getServer().halt(false);
        }
    }
}
