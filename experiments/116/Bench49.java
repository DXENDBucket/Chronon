package research.line;

import example.line.StonePress;
import java.io.IOException;
import java.nio.file.*;
import java.util.*;
import net.minecraft.core.BlockPos;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.Container;
import net.minecraft.world.item.*;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.*;
import net.minecraft.world.level.block.entity.*;
import net.neoforged.fml.common.Mod;
import net.neoforged.neoforge.common.NeoForge;

/** Capture original per-cell fields, event ranks and actual registration order. */
@Mod("line_probe")
public final class Bench49 {
    static final int N=1024;
    static final BlockPos[] pos=new BlockPos[N];
    static final StonePress.Machine[] machines=new StonePress.Machine[N];
    static final HopperBlockEntity[] hoppers=new HopperBlockEntity[N];
    static final BarrelBlockEntity[] in=new BarrelBlockEntity[N],out=new BarrelBlockEntity[N];
    static final int[] before=new int[N],after=new int[N],press=new int[N],pipe=new int[N];
    static final int[] entering=new int[N],leaving=new int[N];
    static final StringBuilder log=new StringBuilder(
        "step,id,source,hopper,input,progress,out,cool,updated,before,after,press,pipe,turns,bulk,fast,eligible,save_ns,time,entering,leaving\n");
    public static int calls,signals;
    static ServerLevel world;
    static boolean active,reload,direct;
    static int age,step,rank;

    public Bench49() {
        NeoForge.EVENT_BUS.addListener(Bench49::before);
        NeoForge.EVENT_BUS.addListener(Bench49::finished);
    }
    static void check(boolean ok) { if (!ok) throw new AssertionError("checkpoint "+step); }
    static int id(BlockPos p) { return p.getX()/2+16*p.getZ(); }
    static void before(StonePress.Before e) {
        int i=id(e.machine.getBlockPos());
        check(active && before[i]==0 && machines[i]==e.machine);
        before[i]=++rank;
        entering[i]=e.machine.getItem(0).getCount();
    }
    static void finished(StonePress.Finished e) {
        int i=id(e.machine.getBlockPos());
        check(active && after[i]==0 && before[i]==rank);
        after[i]=++rank;
        leaving[i]=e.machine.getItem(0).getCount();
    }

    static void observe(Level w,List<TickingBlockEntity> list) {
        if (w!=world || !active) return;
        Arrays.fill(press,0);
        Arrays.fill(pipe,0);
        for (int j=0;j<list.size();j++) {
            var t=list.get(j);
            if (t.isRemoved()) continue;
            var p=t.getPos();
            int i=id(p);
            if (i<0 || i>=N) continue;
            if (p.equals(pos[i])) press[i]=1+j;
            if (p.equals(hoppers[i].getBlockPos())) pipe[i]=1+j;
        }
    }

    static void place(BlockPos p,Block b) {
        check(world.isEmptyBlock(p) && world.setBlockAndUpdate(p,b.defaultBlockState()));
    }
    static void setup(MinecraftServer server) {
        world=server.overworld();
        for (int i=0;i<N;i++) {
            BlockPos p=pos[i]=new BlockPos(2*(i%32),5,2*(i/32));
            if (!reload) {
                place(p.below(),Blocks.BARREL);
                place(p,StonePress.PRESS.get());
                place(p.above(),Blocks.HOPPER);
                place(p.above(2),Blocks.BARREL);
                place(p.east(),Blocks.REDSTONE_BLOCK);
            }
            machines[i]=(StonePress.Machine)world.getBlockEntity(p);
            hoppers[i]=(HopperBlockEntity)world.getBlockEntity(p.above());
            in[i]=(BarrelBlockEntity)world.getBlockEntity(p.above(2));
            out[i]=(BarrelBlockEntity)world.getBlockEntity(p.below());
            if (!reload) in[i].setItem(0,new ItemStack(Items.COBBLESTONE,6));
        }
        if (direct) {
            check(Epoch67.approve(world,pos,N));
            for (int i=0;i<N;i++) {
                Fast65.bind(world,pos[i].above(),hoppers[i]);
                ((Era105)(Object)machines[i]).chronon$bind(out[i]);
            }
            check(Flow83.approve(world,pos,N));
            Fuse97.bind(world);
            Term95.attach(world,N);
        }
        if (reload) {
            step=13;
            record(0);
            step++;
        }
    }

    public static void head(MinecraftServer s) throws IOException {
        if (++age==1) {
            String mode=Files.readString(Path.of("plan.csv")).split(",")[0];
            reload=mode.startsWith("resume");
            direct=mode.endsWith("C");
        }
        if (!reload && age<60) return;
        if (world==null) setup(s);
        Arrays.fill(before,0);
        Arrays.fill(after,0);
        Arrays.fill(entering,0);
        Arrays.fill(leaving,0);
        rank=0;
        Epoch67.select(direct?'C':'P');
        Fast65.enabled=direct;
        Flow83.reset();
        Fuse97.reset();
        Term95.turns=Phase103.bulk=Delta100.hits=0;
        active=true;
    }

    static int count(Container c,Item item) {
        int n=0;
        for (int slot=0;slot<c.getContainerSize();slot++) {
            var s=c.getItem(slot);
            check(s.isEmpty() || s.is(item) && s.getComponentsPatch().isEmpty());
            n+=s.getCount();
        }
        return n;
    }
    static void record(long elapsed) {
        Phase103.audit=true;
        for (int i=0;i<N;i++) {
            int a=count(in[i],Items.COBBLESTONE),b=count(hoppers[i],Items.COBBLESTONE);
            int c=count(machines[i],Items.COBBLESTONE),d=count(out[i],Items.STONE);
            check(a+b+c+d==6);
            var h=(Time96)(Object)hoppers[i];
            log.append(step);
            for (long v:new long[]{i,a,b,c,machines[i].progress(),d,h.chronon$cool(),
                    h.chronon$time()==world.getGameTime()?1:0,before[i],after[i],press[i],pipe[i],Term95.turns,
                    Phase103.bulk,Delta100.hits,Epoch67.live()?1:0,elapsed,world.getGameTime(),
                    entering[i],leaving[i]}) log.append(',').append(v);
            log.append('\n');
        }
        Phase103.audit=false;
    }

    static void snapshot() throws IOException {
        var root=Path.of("world");
        var target=Path.of("checkpoint");
        try (var files=Files.walk(root)) {
            for (var p:files.toList()) {
                if (p.endsWith("session.lock")) continue;
                check(!Files.isSymbolicLink(p));
                var dest=target.resolve(root.relativize(p));
                if (Files.isDirectory(p)) Files.createDirectories(dest);
                else Files.copy(p,dest);
            }
        }
    }
    public static void tail(MinecraftServer server) throws IOException {
        if (!active) return;
        active=false;
        long elapsed=0;
        if (step==13) {
            long a=System.nanoTime();
            check(server.saveEverything(true,true,true));
            elapsed=System.nanoTime()-a;
            snapshot();
        }
        record(elapsed);
        if (++step==41) {
            Files.writeString(Path.of("ticks.csv"),log);
            System.out.println("AUDIT49 checkpoint");
            System.out.println("DONE49 "+(reload?27:41));
            server.halt(false);
        }
    }
    public static void enter() {}
    public static void leave() {}
    public static void task() {}
    public static void save() {}
}
