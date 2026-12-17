package research.line;

import example.line.StonePress;
import java.io.*;
import java.nio.file.*;
import java.util.*;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.Container;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.HopperBlock;
import net.minecraft.world.level.block.entity.BarrelBlockEntity;
import net.minecraft.world.level.block.entity.HopperBlockEntity;
import net.neoforged.fml.common.Mod;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.event.tick.ServerTickEvent;

/** External observer and deterministic player substitutes. Only loaded by the disposable lab. */
@Mod("line_probe")
public final class LineLab {
    static final int FIRST = Integer.getInteger("line.first");
    static final int LAST = Integer.getInteger("line.last");
    static final String[] NAMES = {"solo","queue","full"};
    static final BlockPos[] POS = {new BlockPos(18,5,20),new BlockPos(23,5,20),new BlockPos(28,5,20)};
    final Map<Integer,List<String[]>> actions = new HashMap<>();
    final StringBuilder trace = new StringBuilder(
            "tick,station,step,source,hopper,input,work,output,filler,power,enabled,held,slots\n");
    final int[] held = new int[3];
    int age, tick, deny, replace;
    ServerLevel world;

    public LineLab() throws IOException {
        List<String> lines=Files.readAllLines(Path.of("actions.csv"));
        for (String line:lines.subList(1,lines.size())) {
            String[] v=line.split(",");
            actions.computeIfAbsent(Integer.parseInt(v[0]), k->new ArrayList<>()).add(v);
        }
        NeoForge.EVENT_BUS.addListener(this::head);
        NeoForge.EVENT_BUS.addListener(this::tail);
        NeoForge.EVENT_BUS.addListener(this::before);
        NeoForge.EVENT_BUS.addListener(this::finished);
    }

    static void require(boolean ok) {
        if (!ok) throw new AssertionError("fixture");
    }

    void install(int i) {
        BlockPos p=POS[i];
        for (int y=-1;y<=2;y++) require(world.isEmptyBlock(p.above(y)));
        require(world.isEmptyBlock(p.east()));
        world.setBlockAndUpdate(p.below(),Blocks.BARREL.defaultBlockState());
        world.setBlockAndUpdate(p,StonePress.PRESS.get().defaultBlockState());
        world.setBlockAndUpdate(p.above(),Blocks.HOPPER.defaultBlockState());
        world.setBlockAndUpdate(p.above(2),Blocks.BARREL.defaultBlockState());
        var source=(BarrelBlockEntity)world.getBlockEntity(p.above(2));
        source.setItem(0,new ItemStack(Items.COBBLESTONE,i==1?3:1));
        source.setChanged();
        if (i==2) {
            var barrel=bottom(i);
            barrel.setItem(0,new ItemStack(Items.STONE,64));
            for (int slot=1;slot<27;slot++) barrel.setItem(slot,new ItemStack(Items.DIRT,64));
            barrel.setChanged();
        }
    }

    BarrelBlockEntity bottom(int i) {
        return (BarrelBlockEntity)world.getBlockEntity(POS[i].below());
    }

    static int count(Container c, Item type, int first, int end) {
        int sum=0;
        for (int slot=first;slot<end;slot++) {
            ItemStack s=c.getItem(slot);
            if (s.isEmpty()) continue;
            require(s.is(type) && s.getComponentsPatch().isEmpty() && s.getCount()<=s.getMaxStackSize());
            sum+=s.getCount();
        }
        return sum;
    }

    // The aggregate type/count checks below already force slots 1..26 of the full barrel
    // to be 26 full stacks of dirt. Record every occupied slot in the remaining ranges.
    static String slots(Container c,int end) {
        StringJoiner occupied=new StringJoiner("+").setEmptyValue("-");
        for (int i=0;i<end;i++) {
            var stack=c.getItem(i);
            if (!stack.isEmpty()) occupied.add(i+"="+stack.getCount());
        }
        return occupied.toString();
    }

    void observe(int i,String step) {
        BlockPos p=POS[i];
        var source=(BarrelBlockEntity)world.getBlockEntity(p.above(2));
        var hopper=(HopperBlockEntity)world.getBlockEntity(p.above());
        var machine=(StonePress.Machine)world.getBlockEntity(p);
        var out=bottom(i);
        int other=i==2?count(out,Items.DIRT,1,27):0;
        trace.append(tick).append(',').append(NAMES[i]).append(',').append(step)
            .append(',').append(count(source,Items.COBBLESTONE,0,27))
            .append(',').append(count(hopper,Items.COBBLESTONE,0,5))
            .append(',').append(count(machine,Items.COBBLESTONE,0,1))
            .append(',').append(machine.progress())
            .append(',').append(count(out,Items.STONE,0,i==2?1:27))
            .append(',').append(other)
            .append(',').append(world.hasNeighborSignal(p)?1:0)
            .append(',').append(world.getBlockState(p.above()).getValue(HopperBlock.ENABLED)?1:0)
            .append(',').append(held[i]).append(',')
            .append(slots(source,27)).append('|').append(slots(hopper,5)).append('|')
            .append(slots(machine,1)).append('|').append(slots(out,i==2?1:27)).append('\n');
    }

    void head(ServerTickEvent.Pre event) {
        if (++age<40) return;
        world=event.getServer().overworld();
        tick=FIRST+age-40;
        deny=replace=-1;
        for (int i=0;i<3;i++) {
            if (tick==1) install(i);
            observe(i,"begin");
        }
        for (String[] a:actions.getOrDefault(tick,List.of())) {
            int i=List.of(NAMES).indexOf(a[1]);
            BlockPos power=POS[i].east();
            switch (a[2]) {
                case "read" -> {}
                case "on" -> require(world.setBlockAndUpdate(power,Blocks.REDSTONE_BLOCK.defaultBlockState()));
                case "off" -> require(world.setBlockAndUpdate(power,Blocks.AIR.defaultBlockState()));
                case "cancel" -> deny=i;
                case "refill" -> replace=i;
                case "take" -> {
                    ItemStack s=bottom(i).removeItem(0,1);
                    require(s.is(Items.STONE) && s.getCount()==1);
                    held[i]++;
                }
                default -> throw new AssertionError(a[2]);
            }
            observe(i,a[2]);
        }
    }

    int station(StonePress.Machine m) {
        int i=List.of(POS).indexOf(m.getBlockPos());
        require(i>=0 && world!=null && world.getBlockEntity(POS[i])==m);
        return i;
    }

    void before(StonePress.Before event) {
        int i=station(event.machine);
        observe(i,"attempt");
        if (i==deny) event.setCanceled(true);
        if (i==replace) {
            require(held[i]==1);
            held[i]--;
            var b=bottom(i);
            var old=b.getItem(0);
            require(old.is(Items.STONE) && old.getCount()==63);
            b.setItem(0,old.copyWithCount(64));
            b.setChanged();
            observe(i,"listener_filled");
        }
        observe(i,event.isCanceled()?"denied":"approved");
    }

    void finished(StonePress.Finished event) {
        observe(station(event.machine),"finished");
    }

    void tail(ServerTickEvent.Post event) {
        if (age<40) return;
        for (int i=0;i<3;i++) observe(i,"end");
        if (tick==LAST) {
            try {
                Files.writeString(Path.of("line.csv"),trace);
            } catch (IOException e) { throw new UncheckedIOException(e); }
            System.out.println("LINE48_OK "+FIRST+" "+LAST);
            event.getServer().halt(false);
        }
    }
}
