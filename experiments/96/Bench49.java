package research.line;

import java.nio.file.*;
import java.io.IOException;
import net.minecraft.core.BlockPos;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.item.*;
import net.minecraft.world.level.block.*;
import net.minecraft.world.level.block.entity.*;
import net.neoforged.fml.common.Mod;
import net.neoforged.neoforge.common.NeoForge;
import example.line.StonePress;

@Mod("line_probe")
public final class Bench49 {
    static final int N=1024;
    static final BlockPos[] pos=new BlockPos[N];
    static final StonePress.Machine[] machines=new StonePress.Machine[N];
    static final HopperBlockEntity[] hoppers=new HopperBlockEntity[N];
    static final BarrelBlockEntity[] in=new BarrelBlockEntity[N],out=new BarrelBlockEntity[N];
    static final StringBuilder log=new StringBuilder(
        "step,id,turns,live,raw,reserve,pipe,input,work,output,cool,stamp,power,before,made,order,pre,post,held,total,checksum\n");
    public static int calls,signals;
    static int age,step,pre,post,held,before,made;
    static long order;
    static boolean active;
    static ServerLevel w;

    public Bench49() {
        NeoForge.EVENT_BUS.addListener(Bench49::before);
        NeoForge.EVENT_BUS.addListener(Bench49::finished);
    }
    static void check(boolean ok) { if (!ok) throw new AssertionError("bad state "+step); }
    static void before(StonePress.Before e) {
        int i=index(e.machine);
        order=31*order+2*i;
        before++;
        if (step==16 && i==0) {
            pre=machines[1].progress();
            e.setCanceled(true);
        }
        if (step==16 && i==1) {
            var removed=machines[2].removeItem(0,1);
            check(!removed.isEmpty());
            in[2].setItem(1,removed);
        }
    }
    static void finished(StonePress.Finished e) {
        int i=index(e.machine);
        order=31*order+2*i+1;
        made++;
        if (step==16 && i==1) {
            post=machines[0].progress();
            held=machines[2].progress();
        }
        if (step==16 && i==4) check(w.setBlockAndUpdate(pos[6].east(),Blocks.AIR.defaultBlockState()));
    }
    static int index(StonePress.Machine m) {
        var p=m.getBlockPos();
        int i=p.getX()/2+16*p.getZ();
        check(machines[i]==m);
        return i;
    }
    static void place(BlockPos p,Block b) {
        check(w.isEmptyBlock(p) && w.setBlockAndUpdate(p,b.defaultBlockState()));
    }
    static void setup() throws IOException {
        for (int i=0;i<N;i++) {
            var p=pos[i]=new BlockPos(2*(i%32),5,2*(i/32));
            place(p.below(),Blocks.BARREL);
            place(p,StonePress.PRESS.get());
            place(p.above(),Blocks.HOPPER);
            place(p.above(2),Blocks.BARREL);
            place(p.east(),Blocks.REDSTONE_BLOCK);
            machines[i]=(StonePress.Machine)w.getBlockEntity(p);
            hoppers[i]=(HopperBlockEntity)w.getBlockEntity(p.above());
            in[i]=(BarrelBlockEntity)w.getBlockEntity(p.above(2));
            out[i]=(BarrelBlockEntity)w.getBlockEntity(p.below());
            in[i].setItem(0,new ItemStack(Items.COBBLESTONE,6));
        }
        check(Epoch67.approve(w,pos,N));
        for (int i=0;i<N;i++) Fast65.bind(w,pos[i].above(),hoppers[i]);
        check(Flow83.approve(w,pos,N));
        if (Files.readString(Path.of("plan.csv")).startsWith("direct,")) Term95.attach(w,N);
    }

    public static void head(MinecraftServer s) throws IOException {
        if (++age<60) return;
        w=s.overworld();
        if (age==60) setup();
        Epoch67.select('C');
        Fast65.enabled=true;
        Flow83.reset();
        Term95.turns=before=made=0;
        pre=post=held=-1;
        order=1;
        active=true;
        if (step==19) place(pos[6].east(),Blocks.REDSTONE_BLOCK);
    }
    static int count(net.minecraft.world.Container b,Item item) {
        int total=0;
        for (int j=0;j<b.getContainerSize();j++) {
            var stack=b.getItem(j);
            check(stack.isEmpty() || stack.is(item) && stack.getComponentsPatch().isEmpty());
            total+=stack.getCount();
        }
        return total;
    }
    public static void tail(MinecraftServer s) throws IOException {
        if (!active) return;
        active=false;
        long hash=1;
        int total=0;
        long[][] first=new long[8][];
        for (int i=0;i<N;i++) {
            var h=(Time96)(Object)hoppers[i];
            int raw=count(in[i],Items.COBBLESTONE),reserve=in[i].getItem(1).getCount();
            int pipe=count(hoppers[i],Items.COBBLESTONE),input=count(machines[i],Items.COBBLESTONE);
            int output=count(out[i],Items.STONE);
            check(raw+pipe+input+output==6 && h.chronon$time()==w.getGameTime());
            total+=output;
            long[] row={raw-reserve,reserve,pipe,input,machines[i].progress(),output,h.chronon$cool(),
                        h.chronon$time(),w.hasNeighborSignal(pos[i])?1:0};
            for (long v:row) hash=hash*31+v;
            if (i<8) first[i]=row;
        }
        for (int i=0;i<first.length;i++) {
            log.append(step).append(',').append(i).append(',').append(Term95.turns).append(',').append(Epoch67.live()?1:0);
            for (long x:first[i]) log.append(',').append(x);
            for (long x:new long[]{before,made,order,pre,post,held,total,hash}) log.append(',').append(x);
            log.append('\n');
        }
        if (++step==41) {
            System.out.println("AUDIT49 view");
            Files.writeString(Path.of("ticks.csv"),log);
            System.out.println("DONE49 "+step);
            s.halt(false);
        }
    }
    public static void enter() {}
    public static void leave() {}
    public static void save() {}
    public static void task() {}
}
