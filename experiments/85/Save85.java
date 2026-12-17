package research.line;

import example.line.StonePress;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import net.minecraft.core.BlockPos;
import net.minecraft.world.Container;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.entity.BarrelBlockEntity;
import net.minecraft.world.level.block.entity.HopperBlockEntity;
import net.neoforged.fml.common.Mod;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.event.tick.ServerTickEvent;
import research.guard.Cool65;

@Mod("line_probe")
public final class Save85 {
    static final BlockPos P = new BlockPos(18, 5, 20);
    static final BlockPos B = P.below();
    static final BlockPos H = P.above();
    static final BlockPos S = P.above(2);
    static final BlockPos R = P.east();
    static final Path REGION = Path.of("world", "region", "r.0.0.mca");

    final StringBuilder csv = new StringBuilder(
            "t,source,hopper,input,progress,out,cool,dirty,elapsed_ns,after,live\n");
    int age;

    public Save85() {
        NeoForge.EVENT_BUS.addListener(this::head);
        NeoForge.EVENT_BUS.addListener(this::tail);
    }

    static void place(Level w, BlockPos pos, Block block) {
        w.setBlockAndUpdate(pos, block.defaultBlockState());
        if (!w.getBlockState(pos).is(block))
            throw new AssertionError("Placement failed at " + pos);
    }

    static int plainCount(Container inventory, Item expected) {
        ItemStack first = inventory.getItem(0);
        if (!first.isEmpty() && (!first.is(expected) || !first.getComponentsPatch().isEmpty()))
            throw new AssertionError("Unexpected stack in slot 0: " + first);
        for (int slot = 1; slot < inventory.getContainerSize(); slot++) {
            if (!inventory.getItem(slot).isEmpty())
                throw new AssertionError("Expected empty slot " + slot);
        }
        return first.isEmpty() ? 0 : first.getCount();
    }

    void head(ServerTickEvent.Pre event) {
        int t = ++age - 40;
        if (t < 0 || t > 32) return;
        if (t == 0) {
            var w = event.getServer().overworld();
            for (BlockPos pos : new BlockPos[]{B, P, H, S, R}) {
                if (!w.getBlockState(pos).isAir())
                    throw new AssertionError("Expected initial air at " + pos);
            }
            place(w, B, Blocks.BARREL);
            place(w, P, StonePress.PRESS.get());
            place(w, H, Blocks.HOPPER);
            place(w, S, Blocks.BARREL);
            place(w, R, Blocks.REDSTONE_BLOCK);
            var source = (BarrelBlockEntity) w.getBlockEntity(S);
            source.setItem(0, new ItemStack(Items.COBBLESTONE, 3));
            if (!Epoch67.approve(w, new BlockPos[]{P}, 1))
                throw new AssertionError("Epoch67 approval failed");
            if (!Flow83.approve(w, new BlockPos[]{P}, 1))
                throw new AssertionError("Flow83 approval failed");
        }
        Epoch67.select('C');
        Flow83.reset();
    }

    void tail(ServerTickEvent.Post event) {
        int t = age - 40;
        if (t < 0 || t > 32) return;
        var server = event.getServer();
        var w = server.overworld();
        var source = (BarrelBlockEntity) w.getBlockEntity(S);
        var hopper = (HopperBlockEntity) w.getBlockEntity(H);
        var machine = (StonePress.Machine) w.getBlockEntity(P);
        var out = (BarrelBlockEntity) w.getBlockEntity(B);

        int sourceCount = plainCount(source, Items.COBBLESTONE);
        int hopperCount = plainCount(hopper, Items.COBBLESTONE);
        int inputCount = plainCount(machine, Items.COBBLESTONE);
        int progress = machine.progress();
        int outCount = plainCount(out, Items.STONE);
        int cool = ((Cool65) hopper).chronon$cool();
        boolean dirty = w.getChunkAt(P).isUnsaved();
        boolean live = Epoch67.live();
        boolean after = dirty;
        long elapsed = 0L;

        try {
            switch (t) {
                case 0, 11, 16, 23, 32 -> {
                    // Time only the save call, not the state read or snapshot copy.
                    long start = System.nanoTime();
                    server.saveEverything(true, true, true);
                    elapsed = System.nanoTime() - start;
                    after = w.getChunkAt(P).isUnsaved();
                    Files.copy(REGION, Path.of("step" + t + ".mca"));
                }
                default -> { }
            }

            csv.append(t).append(',').append(sourceCount).append(',').append(hopperCount)
                    .append(',').append(inputCount).append(',').append(progress)
                    .append(',').append(outCount).append(',').append(cool)
                    .append(',').append(dirty ? 1 : 0).append(',').append(elapsed)
                    .append(',').append(after ? 1 : 0).append(',').append(live ? 1 : 0)
                    .append('\n');

            if (t == 32) {
                Files.writeString(Path.of("line.csv"), csv, StandardOpenOption.CREATE_NEW,
                        StandardOpenOption.WRITE);
                System.out.println("LINE48_OK 1 3");
                server.halt(false);
            }
        } catch (IOException ex) {
            throw new UncheckedIOException(ex);
        }
    }
}
