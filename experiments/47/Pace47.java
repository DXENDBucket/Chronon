package chronon;

import com.sun.management.ThreadMXBean;
import dev.chronon.neoforge.EntitySensors;
import java.io.*;
import java.lang.management.ManagementFactory;
import java.nio.file.*;
import java.util.*;
import java.util.function.Predicate;
import net.minecraft.server.MinecraftServer;
import net.minecraft.world.entity.Entity;
import net.neoforged.fml.common.Mod;

public final class Pace47 implements Predicate<Entity>, EntitySensors.Filter {
    @Mod("chronon_paced_lab")
    public static final class Entry {}
    public static final boolean DETAIL=Boolean.getBoolean("chronon.detail");
    static final String ORDER=System.getProperty("chronon.order");
    static final ThreadMXBean bean=(ThreadMXBean)ManagementFactory.getThreadMXBean();
    static final List<String> rows=new ArrayList<>();
    static final ArrayDeque<String> phases=new ArrayDeque<>();
    static final long[] starts=new long[10],durations=new long[10];
    static final int[] calls=new int[10];
    static Pace47 active;
    static boolean measuring;
    static int age,complete,last,saves,queue;
    static long cpu,allocated,begin,mid,finish,epoch;

    final Fixture f;
    final EntitySensors batch;
    final char mode;
    final int warm,total;
    final String phase;
    final boolean verify;
    final List<List<Entity>> expected=new ArrayList<>();
    long[] tape;
    int step,slot,passed,hits,cursor,used;
    long predicates,results,legacy;
    String route;
    long buildNs,buildBytes;

    Pace47(MinecraftServer server,String line) {
        var v=line.split(",");
        mode=v[0].charAt(0);
        phase=v[1];
        verify=mode=='V';
        warm=Integer.parseInt(v[6]);
        total=warm+Integer.parseInt(v[7]);
        long before=bean.getCurrentThreadAllocatedBytes(),at=System.nanoTime();
        f=new Fixture(server.overworld(),Integer.parseInt(v[2]),Integer.parseInt(v[3]),
                v[4].equals("1"),Integer.parseInt(v[5]),mode=='I'||verify);
        batch=(mode=='B'||verify)?EntitySensors.of(Arrays.asList(f.boxes)):null;
        if (verify) tape=new long[4096];
        buildNs=System.nanoTime()-at;
        buildBytes=bean.getCurrentThreadAllocatedBytes()-before;
    }

    static void check(boolean ok,String message) {
        if (!ok) throw new AssertionError(message);
    }

    static long id(Entity e) { return e.getUUID().getLeastSignificantBits(); }

    boolean reference(Entity e) {
        if (used==tape.length) tape=Arrays.copyOf(tape,used*2);
        tape[used++]=((long)slot<<32)|id(e);
        legacy=31*legacy+id(e);
        return ((id(e)+step)&1)==0;
    }

    void oracle() {
        expected.clear();
        used=0;
        legacy=1;
        for (slot=0;slot<f.boxes.length;slot++) {
            legacy=31*legacy-slot;
            var row=f.world.getEntities((Entity)null,f.boxes[slot],this::reference);
            expected.add(row);
            legacy=31*legacy-row.size();
            for (var e:row) legacy=31*legacy+id(e);
        }
    }

    @Override public boolean test(Entity e) { return test(slot,e); }
    @Override public boolean test(int i,Entity e) {
        long key=((long)i<<32)|id(e);
        if (verify) check(cursor<used && tape[cursor++]==key,"predicate order");
        passed++;
        predicates=31*predicates+key;
        return ((id(e)+step)&1)==0;
    }

    void consume(int i,List<Entity> row) {
        hits+=row.size();
        results=31*(31*results-i)-row.size();
        if (verify) check(row.size()==expected.get(i).size(),"result size");
        for (int j=0;j<row.size();j++) {
            Entity e=row.get(j);
            if (verify) check(e==expected.get(i).get(j),"result identity");
            results=31*results+id(e);
        }
    }

    void scan(boolean useBatch) {
        predicates=results=1;
        passed=hits=cursor=0;
        if (useBatch) {
            var result=batch.scanReadOnly(f.world,this);
            route=result.route().name();
            check(result.hits().size()==f.boxes.length,"slots");
            for (int i=0;i<f.boxes.length;i++) consume(i,result.hits().get(i));
        } else {
            route=mode=='H'?"HOST":"INDEX";
            for (slot=0;slot<f.boxes.length;slot++) consume(slot,f.query(slot,this));
        }
        if (verify) check(cursor==used,"missed predicate");
    }

    void run() {
        f.inputs(step);
        if (DETAIL) mid=System.nanoTime();
        if (verify) {
            oracle();
            scan(false);
            long a=predicates,b=results;
            scan(true);
            check(a==predicates && b==results,"checksum");
        } else scan(mode=='B');
        if (DETAIL) finish=System.nanoTime();
    }

    public static void head(MinecraftServer server) throws IOException {
        if (++age<60) return;
        if (age==60) {
            var plan=Files.readAllLines(Path.of("plan.csv"));
            for (char c:ORDER.toCharArray()) for (String s:plan) phases.add(c+","+s);
            epoch=System.nanoTime();
            var header=new StringBuilder("tick,path,phase,t,begin_ns,wall_ns,cpu_start,cpu_end,alloc_B,heap_B,qin,qout,done,saves,moved,crossed,motion,reused,tests,hits,predicates,results,legacy,route,setup_ns,setup_B,move_ns,query_ns");
            for (String name:List.of("children","levels","chunks","simulation","tracking","entities","blocks","levelEvents","serverEvents","save"))
                header.append(",").append(name).append("_ns,").append(name).append("_n");
            rows.add(header.toString());
        }
        if (active==null) active=new Pace47(server,phases.remove());
        Arrays.fill(calls,0);
        Arrays.fill(durations,0);
        queue=server.getPendingTasksCount();
        saves=0;
        cpu=bean.getCurrentThreadCpuTime();
        allocated=bean.getCurrentThreadAllocatedBytes();
        measuring=true;
        begin=System.nanoTime();
        active.run();
    }

    public static void enter(int i) {
        if (!measuring) return;
        check(starts[i]==0,"nested stage");
        starts[i]=System.nanoTime();
    }
    public static void leave(int i) {
        if (!measuring) return;
        long end=System.nanoTime();
        check(starts[i]!=0,"missing start");
        durations[i]+=end-starts[i];
        starts[i]=0;
        calls[i]++;
    }
    public static void saving() {
        if (measuring) { saves++; if (DETAIL) enter(9); }
    }
    public static void saved() { if (DETAIL) leave(9); }
    public static void task() { complete++; }

    public static void tail(MinecraftServer server) throws IOException {
        if (!measuring) return;
        long end=System.nanoTime();
        measuring=false;
        long bytes=bean.getCurrentThreadAllocatedBytes()-allocated;
        long stop=bean.getCurrentThreadCpuTime();
        var rt=Runtime.getRuntime();
        long heap=rt.totalMemory()-rt.freeMemory();
        var a=active;
        var f=a.f;
        var line=new StringBuilder().append(age).append(',').append(a.mode).append(',').append(a.phase);
        append(line,a.step-a.warm,begin-epoch,end-begin,cpu,stop,bytes,heap,queue,server.getPendingTasksCount(),
               complete-last,saves,f.moved,f.crossed,f.motion,f.reused,a.passed,a.hits,a.predicates,a.results,a.legacy);
        last=complete;
        line.append(',').append(a.route);
        append(line,a.step==0?a.buildNs:0,a.step==0?a.buildBytes:0,DETAIL?mid-begin:0,DETAIL?finish-mid:0);
        for (int i=0;i<calls.length;i++) {
            check(starts[i]==0,"open stage");
            append(line,durations[i],calls[i]);
        }
        rows.add(line.toString());
        if (++a.step==a.total) {
            f.checkTicking(a.total);
            f.clear();
            System.out.println("PACED47 "+a.mode+" "+a.phase+" "+age);
            active=null;
            if (phases.isEmpty()) {
                Files.writeString(Path.of("ticks.csv"),String.join("\n",rows)+"\n");
                System.out.println("DONE47 "+(rows.size()-1));
                server.halt(false);
            }
        }
    }
    static void append(StringBuilder line,long... values) {
        for (long v:values) line.append(',').append(v);
    }
}
