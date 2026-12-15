package example;

import com.sun.management.ThreadMXBean;
import dev.chronon.neoforge.EntitySensors;
import dev.chronon.neoforge.EntitySensors.Route;
import java.io.*;
import java.lang.management.ManagementFactory;
import java.nio.file.*;
import java.util.*;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.decoration.ArmorStand;
import net.minecraft.world.phys.AABB;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.event.tick.ServerTickEvent;

/** Separate test jar only. Always requires an explicit opt-in from the isolated runner. */
@EventBusSubscriber(modid="chronon_example")
public final class Probe {
    private static final int N=384, Q=1024, WARM=160, SAMPLE=240;
    private static final ThreadMXBean BEAN=(ThreadMXBean)ManagementFactory.getThreadMXBean();
    private static final List<String> rows=new ArrayList<>();
    private static final String[] names={"jit","spread_low","spread_high","dense_low","dense_high"};
    private static int phase, t, age;
    private static final int pair=Integer.getInteger("chronon.probe",0);
    private static final ArmorStand[] actors=new ArmorStand[N];
    private static EntitySensors sensors;
    private static Random rng;
    private static long setup;

    private static ArmorStand spawn(ServerLevel w,double x,double z,int id) {
        ArmorStand e=new ArmorStand(w,x,10,z);
        e.setUUID(new UUID(100,id));
        e.setNoGravity(true);
        if (!w.addFreshEntity(e)) throw new AssertionError("spawn failed");
        return e;
    }

    private static void check(boolean ok,String message) {
        if(!ok) throw new AssertionError(message);
    }

    private static void verify(ServerLevel w,EntitySensors plan,Entity except,Route expected) {
        List<String> a=new ArrayList<>(), b=new ArrayList<>();
        var host=plan.direct(w,except,(slot,e)->{a.add(slot+"/"+e.getId());return slot%2==0;});
        var batch=plan.scanReadOnly(w,except,(slot,e)->{b.add(slot+"/"+e.getId());return slot%2==0;});
        check(batch.route()==expected,"route "+batch.route()+" expected "+expected);
        check(host.hits().equals(batch.hits()) && a.equals(b),"predicate or result order");
    }

    private static void lifecycle(ServerLevel w) {
        AABB zone=new AABB(14,9,14,18,13,18);
        List<AABB> boxes=List.of(zone,zone,new AABB(16,9,14,20,13,18));
        var plan=EntitySensors.of(boxes);
        verify(w,plan,null,Route.BATCH);
        var a=spawn(w,15,15,1001);
        var b=spawn(w,15,15,1002);
        var c=spawn(w,17,17,1003);
        verify(w,plan,null,Route.BATCH);
        verify(w,plan,b,Route.BATCH);
        check(new DetectorArray(boxes).sample(w,b).get(0).equals(List.of(a,c)),"consumer");
        a.setPos(40,10,40);
        verify(w,plan,null,Route.BATCH);
        a.setPos(15,10,15);
        check(plan.scanReadOnly(w,(i,e)->true).hits().get(0).equals(List.of(b,a,c)),"reinsert order");
        a.setPos(13.75,10,15);
        verify(w,plan,null,Route.BATCH);
        check(!plan.scanReadOnly(w,(i,e)->true).hits().get(0).contains(a),"touching");
        a.setBoundingBox(a.getBoundingBox().inflate(.125,0,.125));
        verify(w,plan,null,Route.BATCH);
        check(plan.scanReadOnly(w,(i,e)->true).hits().get(0).contains(a),"resize");
        a.setBoundingBox(a.getBoundingBox().inflate(4));
        verify(w,plan,null,Route.UNSUPPORTED_ENTITY);
        a.discard();
        verify(w,plan,null,Route.BATCH);
        verify(w,EntitySensors.of(List.of(zone)),null,Route.GEOMETRY);
        verify(w,EntitySensors.of(List.of(zone,zone.move(256,0,0))),null,Route.GEOMETRY);
        System.setProperty("chronon.disableBatch","true");
        try { verify(w,plan,null,Route.DISABLED); }
        finally { System.clearProperty("chronon.disableBatch"); }
        int[] calls={0};
        try {
            plan.scanReadOnly(w,(i,e)->{ calls[0]++; throw new IllegalStateException("user filter"); });
            throw new AssertionError("swallowed exception");
        } catch (IllegalStateException ex) { check(calls[0]==1,"filter replay"); }
        b.discard();
        c.discard();
        System.out.println("CHRONON lifecycle OK");
    }

    private static double coord(Random r) {
        return 32+(r.nextDouble()-.5)*(phase<3?60:12);
    }

    private static void init(ServerLevel w) {
        rng=new Random(100);
        Random sites=new Random(42);
        for (int i=0;i<N;i++) actors[i]=spawn(w,coord(rng),coord(rng),i+1);
        var boxes=new ArrayList<AABB>();
        for(int i=0;i<Q;i++) {
            double x=coord(sites),z=coord(sites);
            boxes.add(new AABB(x-1,9,z-1,x+1,13,z+1));
        }
        long before=System.nanoTime();
        sensors=EntitySensors.of(boxes);
        setup=System.nanoTime()-before;
        System.out.println("CHRONON "+names[phase]);
    }

    private static final class Trace implements EntitySensors.Filter {
        long hash=1;
        int tested;
        @Override public boolean test(int slot,Entity e) {
            long id=e.getUUID().getLeastSignificantBits();
            hash=(hash*31+slot)*31+id;
            tested++;
            return ((id+t)&1)==0;
        }
    }

    private record Sample(long ns,long allocated,long hash,int tested,List<List<Entity>> hits) {}

    private static Sample measure(ServerLevel w,boolean batch) {
        Trace trace=new Trace();
        long bytes=BEAN.getCurrentThreadAllocatedBytes();
        long start=System.nanoTime();
        var r=batch?sensors.scanReadOnly(w,trace):sensors.direct(w,null,trace);
        long ns=System.nanoTime()-start;
        bytes=BEAN.getCurrentThreadAllocatedBytes()-bytes;
        check(r.route()==(batch?Route.BATCH:Route.DIRECT),"unexpected fallback");
        return new Sample(ns,bytes,trace.hash,trace.tested,r.hits());
    }

    @SubscribeEvent
    public static void tick(ServerTickEvent.Post event) {
        if (pair<=0 || ++age<60 || phase>=names.length) return;
        var server=event.getServer();
        ServerLevel w=server.overworld();
        if(age==60) {
            lifecycle(w);
            server.tickRateManager().requestGameToSprint(10000);
            rows.add("phase,t,direct_first,moved,tested,returned,trace,direct_ns,batch_ns,direct_B,batch_B,compile_ns");
        }
        if(t==0) init(w);
        int moved=0;
        for(var a:actors) if(rng.nextInt(1000)<(phase==2 || phase==4 ? 750 : 10)) {
            a.setPos(coord(rng),10,coord(rng));
            moved++;
        }
        boolean first=((t+pair)&1)==0;
        Sample a=measure(w,!first), b=measure(w,first);
        Sample d=first?a:b, c=first?b:a;
        check(d.hash==c.hash && d.tested==c.tested && d.hits.equals(c.hits),"mismatch "+phase+"/"+t);
        if(phase>0 && t>=WARM) {
            int returned=0;
            for (var list:d.hits) returned+=list.size();
            rows.add(names[phase]+","+(t-WARM)+","+first+","+moved+","+d.tested+","+returned+","+d.hash+
                ","+d.ns+","+c.ns+","+d.allocated+","+c.allocated+","+(t==WARM?setup:0));
        }
        if (++t==(phase==0?600:WARM+SAMPLE)) {
            for (var actor:actors) actor.discard();
            t=0;
            if (++phase==names.length) {
                try { Files.write(Path.of("paired.csv"),rows); }
                catch (IOException e) { throw new UncheckedIOException(e); }
                server.halt(false);
            }
        }
    }
}
