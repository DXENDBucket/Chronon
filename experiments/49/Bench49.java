package research.line;

import com.sun.management.ThreadMXBean;
import example.line.StonePress;
import java.io.IOException;
import java.lang.management.ManagementFactory;
import java.nio.file.*;
import java.util.*;
import net.minecraft.core.BlockPos;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.item.*;
import net.minecraft.world.level.block.*;
import net.minecraft.world.level.block.entity.*;
import net.neoforged.fml.common.Mod;
import net.neoforged.neoforge.common.NeoForge;

/** The production mod has no knowledge of the benchmark. All paths run at the host's normal rate. */
@Mod("line_probe")
public final class Bench49 {
    static final int N=4096;
    record Phase(String name,int n,int warm,int length) {}
    static final ArrayDeque<Phase> plan=new ArrayDeque<>();
    static final BlockPos[] pos=new BlockPos[N];
    static final StonePress.Machine[] machines=new StonePress.Machine[N];
    static final BarrelBlockEntity[] in=new BarrelBlockEntity[N],out=new BarrelBlockEntity[N];
    static final HopperBlockEntity[] hoppers=new HopperBlockEntity[N];
    static final ThreadMXBean bean=(ThreadMXBean)ManagementFactory.getThreadMXBean();
    static final StringBuilder log=new StringBuilder(
        "tick,phase,t,begin_ns,wall_ns,blocks_ns,levels,alloc_B,heap_B,cpu0,cpu1,qin,qout,done,saves,attempts,made,order,added,calls,signals\n");
    static int age,step,attempts,made,added,queue,done,last,saves,levels;
    public static int calls,signals;
    static long begin,blocks,start,cpu,alloc,epoch,order;
    static Phase phase;
    static boolean active;

    public Bench49() {
        NeoForge.EVENT_BUS.addListener(Bench49::before);
        NeoForge.EVENT_BUS.addListener(Bench49::finished);
    }

    static void check(boolean ok,String s) { if (!ok) throw new AssertionError(s); }
    static void before(StonePress.Before event) {
        check(active && made==attempts,"attempt order");
        attempts++;
        order=31*order+event.machine.getBlockPos().asLong();
    }
    static void finished(StonePress.Finished event) {
        check(active && ++made==attempts,"finish order");
        order=31*order+event.machine.getBlockPos().asLong();
    }

    static void place(ServerLevel level,BlockPos p,Block block) {
        check(level.isEmptyBlock(p) && level.setBlockAndUpdate(p,block.defaultBlockState()),"placement");
    }

    static void install(ServerLevel level) throws IOException {
        for (String row:Files.readAllLines(Path.of("plan.csv"))) {
            String[] c=row.split(",");
            plan.add(new Phase(c[0],Integer.parseInt(c[1]),Integer.parseInt(c[2]),Integer.parseInt(c[3])));
        }
        for (int i=0;i<N;i++) {
            BlockPos p=pos[i]=new BlockPos(1+4*(i%16),5+5*(i/256),1+4*(i/16%16));
            place(level,p.below(),Blocks.BARREL);
            place(level,p,StonePress.PRESS.get());
            place(level,p.above(),Blocks.HOPPER);
            place(level,p.above(2),Blocks.BARREL);
            place(level,p.east(),Blocks.REDSTONE_BLOCK);
            machines[i]=(StonePress.Machine)level.getBlockEntity(p);
            in[i]=(BarrelBlockEntity)level.getBlockEntity(p.above(2));
            out[i]=(BarrelBlockEntity)level.getBlockEntity(p.below());
            hoppers[i]=(HopperBlockEntity)level.getBlockEntity(p.above());
        }
        epoch=System.nanoTime();
    }

    static boolean selected(int i) { return (i*1597%N)<phase.n; }
    static boolean feed() { return phase.name.equals("feed"); }
    static void setup() {
        phase=plan.remove();
        step=0;
        if (phase.n>0 && !feed()) for (int i=0;i<N;i++) if (selected(i))
            machines[i].setItem(0,new ItemStack(Items.COBBLESTONE,phase.length/8));
    }

    public static void head(MinecraftServer server) throws IOException {
        if (++age<60) return;
        if (age==60) install(server.overworld());
        if (phase==null) setup();
        calls=signals=attempts=made=added=saves=levels=0;
        order=1;
        blocks=0;
        queue=server.getPendingTasksCount();
        cpu=bean.getCurrentThreadCpuTime();
        alloc=bean.getCurrentThreadAllocatedBytes();
        active=true;
        begin=System.nanoTime();
        if (feed() && step%16==0 && step+1<phase.length) {
            for (int i=0;i<N;i++) if (selected(i)) {
                check(in[i].isEmpty(),"input occupied");
                in[i].setItem(0,new ItemStack(Items.COBBLESTONE));
                added++;
            }
        }
    }

    public static void enter() { if (active) { check(start==0,"nested"); start=System.nanoTime(); } }
    public static void leave() {
        if (active) { blocks+=System.nanoTime()-start; start=0; levels++; }
    }
    public static void save() { if (active) saves++; }
    public static void task() { done++; }

    static void audit(ServerLevel w) {
        int expected=feed()?phase.length/16:phase.length/8;
        for (int i=0;i<N;i++) {
            BlockPos p=pos[i];
            check(w.getBlockEntity(p)==machines[i] && w.getBlockEntity(p.above(2))==in[i] &&
                  w.getBlockEntity(p.above())==hoppers[i] && w.getBlockEntity(p.below())==out[i],"identity");
            check(w.getBlockState(p.above()).getValue(HopperBlock.ENABLED) &&
                  w.getBlockState(p.east()).is(Blocks.REDSTONE_BLOCK),"supply");
            check(machines[i].isEmpty() && machines[i].progress()==0 && in[i].isEmpty()
                  && hoppers[i].isEmpty(),"undrained");
            for (int slot=0;slot<27;slot++) {
                var s=out[i].getItem(slot);
                if (selected(i) && slot==0)
                    check(s.is(Items.STONE) && s.getCount()==expected && s.getComponentsPatch().isEmpty(),"output");
                else check(s.isEmpty(),"slot");
            }
            if (selected(i)) out[i].setItem(0,ItemStack.EMPTY);
        }
    }

    public static void tail(MinecraftServer server) throws IOException {
        if (!active) return;
        long end=System.nanoTime();
        active=false;
        long bytes=bean.getCurrentThreadAllocatedBytes()-alloc;
        long stop=bean.getCurrentThreadCpuTime();
        var rt=Runtime.getRuntime();
        check(start==0 && levels>0,"stage");
        boolean due=feed()?step>0 && step%16==0:step%8==7;
        check(made==attempts && made==(due?phase.n:0),"delivery "+phase.name+" "+step+" "+made);
        log.append(age).append(',').append(phase.name).append(',').append(step-phase.warm);
        for (long v:new long[]{begin-epoch,end-begin,blocks,levels,bytes,rt.totalMemory()-rt.freeMemory(),
                cpu,stop,queue,server.getPendingTasksCount(),done-last,saves,attempts,made,order,added,calls,signals})
            log.append(',').append(v);
        log.append('\n');
        last=done;
        if (++step==phase.length) {
            audit(server.overworld());
            System.out.println("AUDIT49 "+phase.name+" "+age);
            phase=null;
            if (plan.isEmpty()) {
                Files.writeString(Path.of("ticks.csv"),log);
                System.out.println("DONE49 "+(age-59));
                server.halt(false);
            }
        }
    }
}
