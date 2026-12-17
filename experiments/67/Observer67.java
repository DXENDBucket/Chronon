package research.line;

import example.line.StonePress;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Supplier;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.world.Container;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.BlockGetter;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.LevelReader;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.entity.BarrelBlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.fml.common.Mod;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.event.tick.ServerTickEvent;
import net.neoforged.neoforge.registries.DeferredRegister;

@Mod("line_probe")
public final class Observer67 {
    static final DeferredRegister<Block> BLOCKS = DeferredRegister.create(BuiltInRegistries.BLOCK, "line_probe");
    static final Supplier<Block> SENSOR = BLOCKS.register("watch", Sensor::new);
    static final BlockPos P = new BlockPos(8, 5, 8);
    static final BlockPos B = P.below();
    static final StringBuilder csv = new StringBuilder(
            "t,eligible,active,dirty,notify,bd,bn,seen,bseen,before,finished,input,progress,output,power,silent,store\n");
    static boolean collecting, eligible;
    static int dirty, notifications, bd, bn, seen, bseen, before, finished;
    static Level observedWorld;
    int age;

    static final class Sensor extends Block {
        Sensor() { super(Properties.of().noOcclusion()); }

        @Override protected boolean isSignalSource(BlockState state) { return true; }

        @Override protected int getSignal(BlockState state, BlockGetter level, BlockPos pos, Direction face) {
            return 15;
        }

        @Override public void onNeighborChange(BlockState state, LevelReader world, BlockPos pos, BlockPos source) {
            if (!collecting || world != observedWorld) return;
            if (P.equals(source)) seen++;
            else if (B.equals(source)) bseen++;
        }
    }

    public Observer67(IEventBus bus) {
        BLOCKS.register(bus);
        NeoForge.EVENT_BUS.addListener(this::head);
        NeoForge.EVENT_BUS.addListener(this::tail);
        NeoForge.EVENT_BUS.addListener(this::onBefore);
        NeoForge.EVENT_BUS.addListener(this::onFinished);
    }

    public static void count(BlockPos p, boolean notify) {
        if (!collecting) return;
        if (P.equals(p)) {
            if (notify) notifications++; else dirty++;
        } else if (B.equals(p)) {
            if (notify) bn++; else bd++;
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

    void head(ServerTickEvent.Pre event) {
        int t = ++age - 40;
        if (t < 0 || t > 49) return;
        var w = event.getServer().overworld();
        observedWorld = w;
        collecting = false;
        if (t % 10 == 0) {
            Epoch67.clear();
            if (t == 0) {
                place(w, B, Blocks.BARREL);
                place(w, P, StonePress.PRESS.get());
                place(w, P.above(), Blocks.HOPPER);
                place(w, P.above(2), Blocks.BARREL);
            }
            place(w, P.east(), t == 40 ? SENSOR.get() : Blocks.REDSTONE_BLOCK);
            place(w, B.east(), Blocks.AIR);
            var m = (StonePress.Machine) w.getBlockEntity(P);
            var out = (BarrelBlockEntity) w.getBlockEntity(B);
            m.clearContent();
            out.clearContent();
            m.setItem(0, new ItemStack(Items.COBBLESTONE));
            // The sensor-powered segment is expected to be rejected.
            eligible = Epoch67.approve(w, new BlockPos[]{P}, 1);
        }
        if (t == 18) place(w, P.east(), Blocks.REDSTONE_BLOCK);

        dirty = notifications = bd = bn = seen = bseen = before = finished = 0;
        collecting = true;
        Epoch67.select('C');
    }

    static boolean observes(StonePress.Machine machine) {
        return collecting && machine.getLevel() == observedWorld && P.equals(machine.getBlockPos());
    }

    void onBefore(StonePress.Before event) {
        if (!observes(event.machine)) return;
        if (++before != 1) return;
        // Leave invalidation to Epoch67 and apply each intervention only once.
        switch (age - 40) {
            case 17 -> place(observedWorld, P.east(), Blocks.AIR);
            case 27 -> place(observedWorld, B.east(), SENSOR.get());
            case 37 -> event.setCanceled(true);
            default -> { }
        }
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
        var out = (BarrelBlockEntity) w.getBlockEntity(B);
        csv.append(t);
        for (int n : new int[]{eligible ? 1 : 0, Epoch67.live() ? 1 : 0,
                dirty, notifications, bd, bn, seen, bseen, before, finished,
                plainCount(m, Items.COBBLESTONE), m.progress(), plainCount(out, Items.STONE),
                Epoch67.power, Epoch67.silent, Epoch67.store})
            csv.append(',').append(n);
        csv.append('\n');
        if (t == 49) {
            Epoch67.clear();
            try { Files.writeString(Path.of("line.csv"), csv); }
            catch (IOException ex) { throw new UncheckedIOException(ex); }
            System.out.println("LINE48_OK 1 3");
            event.getServer().halt(false);
        }
    }
}
