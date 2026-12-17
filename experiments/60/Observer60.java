package research.line;

import example.line.StonePress;
import java.io.*;
import java.nio.file.*;
import java.util.function.Supplier;
import net.minecraft.core.*;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.world.item.*;
import net.minecraft.world.level.*;
import net.minecraft.world.level.block.*;
import net.minecraft.world.level.block.entity.*;
import net.minecraft.world.level.block.state.BlockState;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.fml.common.Mod;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.event.tick.ServerTickEvent;
import net.neoforged.neoforge.registries.DeferredRegister;

@Mod("line_probe")
public final class Observer60 {
    static final DeferredRegister<Block> BLOCKS=DeferredRegister.create(BuiltInRegistries.BLOCK,"line_probe");
    static final Supplier<Block> SENSOR=BLOCKS.register("watch",Sensor::new);
    static final BlockPos P=new BlockPos(8,5,8);
    static final StringBuilder csv=new StringBuilder("t,sensor,eligible,dirty,notify,seen,input,progress,output\n");
    static boolean active,eligible;
    static int dirty,notifications,seen;
    int age;

    static final class Sensor extends Block {
        Sensor() { super(Properties.of().noOcclusion()); }
        @Override protected boolean isSignalSource(BlockState state) { return true; }
        @Override protected int getSignal(BlockState state,BlockGetter level,BlockPos pos,Direction face) { return 15; }
        @Override public void onNeighborChange(BlockState state,LevelReader world,BlockPos pos,BlockPos source) {
            if (active && P.equals(source)) seen++;
        }
    }

    public Observer60(IEventBus bus) {
        BLOCKS.register(bus);
        NeoForge.EVENT_BUS.addListener(this::head);
        NeoForge.EVENT_BUS.addListener(this::tail);
    }

    public static void count(BlockPos p,boolean notify) {
        if (active && p.equals(P)) {
            if (notify) notifications++; else dirty++;
        }
    }

    static void place(Level w,BlockPos pos,Block block) {
        if (!w.setBlockAndUpdate(pos,block.defaultBlockState())) throw new AssertionError(pos);
    }

    void head(ServerTickEvent.Pre event) {
        int t=++age-40;
        if (t<0) return;
        var w=event.getServer().overworld();
        if (t==0) {
            place(w,P.below(),Blocks.BARREL);
            place(w,P,StonePress.PRESS.get());
            place(w,P.above(),Blocks.HOPPER);
            place(w,P.above(2),Blocks.BARREL);
        }
        if (t%8==0) {
            Closed60.clear();
            place(w,P.east(),t==8?SENSOR.get():Blocks.REDSTONE_BLOCK);
            var m=(StonePress.Machine)w.getBlockEntity(P);
            m.setItem(0,new ItemStack(Items.COBBLESTONE));
            eligible=Closed60.approve(w,new BlockPos[]{P},1);
            if (eligible!=Closed60.enabled(m)) throw new AssertionError("membership");
        }
        dirty=notifications=seen=0;
        active=true;
    }

    void tail(ServerTickEvent.Post event) {
        if (!active) return;
        active=false;
        int t=age-40;
        var w=event.getServer().overworld();
        var m=(StonePress.Machine)w.getBlockEntity(P);
        var out=(BarrelBlockEntity)w.getBlockEntity(P.below());
        csv.append(t);
        for (int n:new int[]{w.getBlockState(P.east()).is(SENSOR.get())?1:0,eligible?1:0,
                dirty,notifications,seen,m.getItem(0).getCount(),m.progress(),out.getItem(0).getCount()})
            csv.append(',').append(n);
        csv.append('\n');
        if (t==23) {
            Closed60.clear();
            try { Files.writeString(Path.of("line.csv"),csv); }
            catch (IOException ex) { throw new UncheckedIOException(ex); }
            System.out.println("LINE48_OK 1 3");
            event.getServer().halt(false);
        }
    }
}
