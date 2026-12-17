package research.line;

import example.line.StonePress;
import java.io.IOException;
import java.nio.file.*;
import java.util.function.Supplier;
import net.minecraft.core.*;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.item.*;
import net.minecraft.world.level.BlockGetter;
import net.minecraft.world.level.block.*;
import net.minecraft.world.level.block.entity.*;
import net.minecraft.world.level.block.state.BlockState;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.fml.common.Mod;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.event.tick.ServerTickEvent;
import net.neoforged.neoforge.registries.DeferredRegister;

/** No signal queries by the observer during a recorded tick. */
@Mod("line_probe")
public final class Observe49 {
    static final DeferredRegister<Block> BLOCKS=DeferredRegister.create(BuiltInRegistries.BLOCK,"line_probe");
    static final Supplier<Block> SENSOR=BLOCKS.register("metered",Metered::new);
    static final BlockPos[] POS={new BlockPos(18,5,20),new BlockPos(23,5,20),new BlockPos(28,5,20)};
    static final StringBuilder calls=new StringBuilder();
    static boolean armed;
    int age;
    final StringBuilder csv=new StringBuilder("tick,station,reads,directions,hopper,input,work,output\n");

    static final class Metered extends Block {
        Metered() { super(Properties.of().noOcclusion()); }
        @Override protected boolean isSignalSource(BlockState state) { return true; }
        @Override protected int getSignal(BlockState state,BlockGetter level,BlockPos pos,Direction face) {
            if (armed) calls.append(face.getName().charAt(0));
            return 15;
        }
    }

    public Observe49(IEventBus bus) {
        BLOCKS.register(bus);
        NeoForge.EVENT_BUS.addListener(this::head);
        NeoForge.EVENT_BUS.addListener(this::tail);
    }

    static StonePress.Machine machine(ServerLevel w,BlockPos p) {
        return (StonePress.Machine)w.getBlockEntity(p);
    }

    static void place(ServerLevel w,BlockPos p,Block block) {
        if (!w.isEmptyBlock(p) || !w.setBlockAndUpdate(p,block.defaultBlockState())) throw new AssertionError(p);
    }

    void head(ServerTickEvent.Pre e) {
        int t=++age-39;
        if (t<1) return;
        ServerLevel w=e.getServer().overworld();
        if (t==1) for (int i=0;i<3;i++) {
            var p=POS[i];
            place(w,p.below(),Blocks.BARREL);
            if (i==1) place(w,p.above(),Blocks.HOPPER);
            place(w,p,StonePress.PRESS.get());
            if (i==2) place(w,p.above(),Blocks.HOPPER);
            if (i!=0) {
                place(w,p.above(2),Blocks.BARREL);
                ((HopperBlockEntity)w.getBlockEntity(p.above())).setItem(0,new ItemStack(Items.COBBLESTONE));
            }
            place(w,p.east(),i==0?SENSOR.get():Blocks.REDSTONE_BLOCK);
        }
        if (t==2) machine(w,POS[0]).setItem(0,new ItemStack(Items.COBBLESTONE));
        calls.setLength(0);
        armed=true;
    }

    void tail(ServerTickEvent.Post e) {
        armed=false;
        int t=age-39;
        if (t<1) return;
        ServerLevel w=e.getServer().overworld();
        for (int i=0;i<3;i++) {
            var p=POS[i];
            var machine=machine(w,p);
            var out=(BarrelBlockEntity)w.getBlockEntity(p.below());
            int hopper=i==0?0:((HopperBlockEntity)w.getBlockEntity(p.above())).getItem(0).getCount();
            if (i!=0 && !w.getBlockState(p.above()).getValue(HopperBlock.ENABLED)) throw new AssertionError("locked");
            csv.append(t).append(',').append(i).append(',').append(i==0?calls.length():0).append(',')
               .append(i==0?calls.toString():"").append(',').append(hopper).append(',')
               .append(machine.getItem(0).getCount()).append(',').append(machine.progress()).append(',')
               .append(out.getItem(0).getCount()).append('\n');
        }
        if (t==10) {
            try { Files.writeString(Path.of("line.csv"),csv); }
            catch (IOException ex) { throw new java.io.UncheckedIOException(ex); }
            System.out.println("LINE48_OK 1 10");
            e.getServer().halt(false);
        }
    }
}
