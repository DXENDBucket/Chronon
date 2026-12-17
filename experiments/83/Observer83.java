package research.line;

import example.line.StonePress;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Supplier;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.world.Container;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.LevelReader;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.HopperBlock;
import net.minecraft.world.level.block.entity.BarrelBlockEntity;
import net.minecraft.world.level.block.entity.HopperBlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.fml.common.Mod;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.event.tick.ServerTickEvent;
import net.neoforged.neoforge.registries.DeferredRegister;
import research.guard.Cool65;

@Mod("line_probe")
public final class Observer83 {
    static final DeferredRegister<Block> BLOCKS = DeferredRegister.create(BuiltInRegistries.BLOCK, "line_probe");
    static final Supplier<Block> SENSOR = BLOCKS.register("watch", Sensor::new);
    static final BlockPos P = new BlockPos(8, 5, 8);
    static final BlockPos H = P.above();
    static final BlockPos U = H.above();
    static final BlockPos B = P.below();
    static final StringBuilder csv = new StringBuilder(
            "t,e,f,live,source,hopper,input,progress,out,cool,before,finished,hd,hn,ud,un,hs,us,pipe,raw\n");
    static boolean collecting, e, f;
    static int before, finished, hd, hn, ud, un, hs, us;
    static Level observedWorld;
    int age;

    static final class Sensor extends Block {
        Sensor() {
            super(Properties.of().noOcclusion().isRedstoneConductor((state, world, pos) -> false));
        }

        @Override public void onNeighborChange(BlockState state, LevelReader world, BlockPos pos, BlockPos source) {
            if (!collecting || world != observedWorld) return;
            if (H.equals(source)) hs++;
            else if (U.equals(source)) us++;
        }
    }

    public Observer83(IEventBus bus) {
        BLOCKS.register(bus);
        NeoForge.EVENT_BUS.addListener(this::head);
        NeoForge.EVENT_BUS.addListener(this::tail);
        NeoForge.EVENT_BUS.addListener(this::onBefore);
        NeoForge.EVENT_BUS.addListener(this::onFinished);
    }

    public static void count(BlockPos p, boolean notify) {
        if (!collecting) return;
        if (H.equals(p)) {
            if (notify) hn++; else hd++;
        } else if (U.equals(p)) {
            if (notify) un++; else ud++;
        }
    }

    static void place(Level w, BlockPos pos, Block block) {
        if (w.getBlockState(pos).is(block)) return;
        w.setBlockAndUpdate(pos, block.defaultBlockState());
        if (!w.getBlockState(pos).is(block)) throw new AssertionError(pos);
    }

    static int plainCount(Container inventory, Item expected) {
        int total = 0;
        for (int slot = 0; slot < inventory.getContainerSize(); slot++) {
            ItemStack stack = inventory.getItem(slot);
            if (stack.isEmpty()) continue;
            if (!stack.is(expected) || !stack.getComponentsPatch().isEmpty())
                throw new AssertionError("Unexpected stack in slot " + slot + ": " + stack);
            total += stack.getCount();
        }
        return total;
    }

    static void requireDelivered(int t, int expectedOut, int source, int hopper,
                                 int input, int progress, int out) {
        if (source != 0 || hopper != 0 || input != 0 || progress != 0 || out != expectedOut)
            throw new AssertionError("Incomplete delivery at t=" + t + ": source=" + source
                    + ", hopper=" + hopper + ", input=" + input + ", progress=" + progress
                    + ", out=" + out + ", expectedOut=" + expectedOut);
    }

    void head(ServerTickEvent.Pre event) {
        int t = ++age - 40;
        if (t < 0 || t > 120) return;
        var w = event.getServer().overworld();
        observedWorld = w;
        collecting = false;
        if (t == 0 || t == 40 || t == 80) {
            Epoch67.clear(); // Also clears Flow83.
            if (t == 0) {
                place(w, B, Blocks.BARREL);
                place(w, P, StonePress.PRESS.get());
                place(w, H, Blocks.HOPPER);
                place(w, U, Blocks.BARREL);
                place(w, P.east(), Blocks.REDSTONE_BLOCK);
            }
            var m = (StonePress.Machine) w.getBlockEntity(P);
            var hopper = (HopperBlockEntity) w.getBlockEntity(H);
            var source = (BarrelBlockEntity) w.getBlockEntity(U);
            var out = (BarrelBlockEntity) w.getBlockEntity(B);
            requireDelivered(t, 3 * (t / 40), plainCount(source, Items.COBBLESTONE),
                    plainCount(hopper, Items.COBBLESTONE), plainCount(m, Items.COBBLESTONE),
                    m.progress(), plainCount(out, Items.STONE));
            place(w, H.east(), Blocks.AIR);
            place(w, U.east(), Blocks.AIR);
            source.setItem(0, new ItemStack(Items.COBBLESTONE, 3));
            if (t == 80) place(w, U.east(), SENSOR.get());
            e = Epoch67.approve(w, new BlockPos[]{P}, 1);
            f = Flow83.approve(w, new BlockPos[]{P}, 1);
        }

        before = finished = hd = hn = ud = un = hs = us = 0;
        collecting = true;
        Epoch67.select('C');
        Flow83.reset();
    }

    static boolean observes(StonePress.Machine machine) {
        return collecting && machine.getLevel() == observedWorld && P.equals(machine.getBlockPos());
    }

    void onBefore(StonePress.Before event) {
        if (!observes(event.machine)) return;
        if (++before != 1 || age - 40 != 56) return;
        // Let the existing invalidation hooks react to the two placements in order.
        place(observedWorld, H.east(), SENSOR.get());
        place(observedWorld, U.east(), SENSOR.get());
    }

    void onFinished(StonePress.Finished event) {
        if (observes(event.machine)) finished++;
    }

    void tail(ServerTickEvent.Post event) {
        if (!collecting) return;
        collecting = false;
        int t = age - 40;
        var w = event.getServer().overworld();
        var m = (StonePress.Machine) w.getBlockEntity(P);
        var hopper = (HopperBlockEntity) w.getBlockEntity(H);
        var source = (BarrelBlockEntity) w.getBlockEntity(U);
        var out = (BarrelBlockEntity) w.getBlockEntity(B);
        if (hopper.getLastUpdateTime() != w.getGameTime())
            throw new AssertionError("Hopper did not tick at t=" + t + ": last="
                    + hopper.getLastUpdateTime() + ", gameTime=" + w.getGameTime());
        if (!w.getBlockState(H).getValue(HopperBlock.ENABLED))
            throw new AssertionError("Hopper is disabled at t=" + t);

        int sourceCount = plainCount(source, Items.COBBLESTONE);
        int hopperCount = plainCount(hopper, Items.COBBLESTONE);
        int inputCount = plainCount(m, Items.COBBLESTONE);
        int progress = m.progress();
        int outCount = plainCount(out, Items.STONE);
        if (t == 56 && before == 0)
            throw new AssertionError("Missing Before callback at t=56");

        // Keep same-tick completion, invalidation, and fallback observations in one row.
        csv.append(t);
        for (int n : new int[]{e ? 1 : 0, f ? 1 : 0, Epoch67.live() ? 1 : 0,
                sourceCount, hopperCount, inputCount, progress, outCount,
                ((Cool65) hopper).chronon$cool(), before, finished, hd, hn, ud, un, hs, us,
                Flow83.pushed, Flow83.pulled})
            csv.append(',').append(n);
        csv.append('\n');
        if (t == 120) {
            requireDelivered(t, 9, sourceCount, hopperCount, inputCount, progress, outCount);
            Epoch67.clear();
            try { Files.writeString(Path.of("line.csv"), csv); }
            catch (IOException ex) { throw new UncheckedIOException(ex); }
            System.out.println("LINE48_OK 1 3");
            event.getServer().halt(false);
        }
    }
}
