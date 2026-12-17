package research.line;

import java.io.*;
import java.nio.file.*;
import java.util.*;
import net.minecraft.core.*;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.Container;
import net.minecraft.world.entity.item.ItemEntity;
import net.minecraft.world.item.*;
import net.minecraft.world.level.block.*;
import net.minecraft.world.level.block.entity.*;
import net.minecraft.world.level.storage.loot.BuiltInLootTables;
import net.neoforged.fml.common.Mod;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.event.tick.ServerTickEvent;

@Mod("line_probe")
public final class Probe65 {
    private static final int START = 40;
    private static final int LAST_STEP = 23;
    private static final int STATIONS = 9;
    private static final int LAST_SLOT = 26;

    private final List<Trial> trials = new ArrayList<>(STATIONS);
    private final StringBuilder log = new StringBuilder(
        "step,id,source,hopper,out,cool,last,game,loot,skips\n");
    private ServerLevel world;
    private int age;
    private int nextStep;
    private boolean done;

    public Probe65() {
        NeoForge.EVENT_BUS.addListener(this::before);
        NeoForge.EVENT_BUS.addListener(this::after);
    }

    private static void check(boolean ok, String cause) {
        if (!ok) throw new AssertionError(cause);
    }

    private static BlockPos position(int id) {
        return new BlockPos(8 + 4 * id, 5, 8);
    }

    private static void put(ServerLevel w, BlockPos pos, Block block) {
        check(w.isEmptyBlock(pos) && w.setBlockAndUpdate(pos, block.defaultBlockState()),
              "placement at " + pos);
    }

    private static <T extends BlockEntity> T requireEntity(ServerLevel w, BlockPos pos,
                                                           Class<T> type) {
        BlockEntity entity = w.getBlockEntity(pos);
        check(type.isInstance(entity) && !entity.isRemoved(), "block entity at " + pos);
        return type.cast(entity);
    }

    private static ItemStack cobble() {
        return new ItemStack(Items.COBBLESTONE);
    }

    private static int total(Container inventory) {
        int total = 0;
        for (int slot = 0; slot < inventory.getContainerSize(); slot++) {
            ItemStack stack = inventory.getItem(slot);
            if (stack.isEmpty()) continue;
            check(stack.is(Items.COBBLESTONE) && stack.getCount() == 1
                  && stack.getComponentsPatch().isEmpty(), "unexpected stack at slot " + slot);
            total++;
        }
        return total;
    }

    private static final class Trial {
        final int id;
        final ServerLevel w;
        final BlockPos p;
        final BlockPos sourcePos;
        final BlockPos lockPos;
        final HopperBlockEntity hopper;
        final BarrelBlockEntity output;
        BarrelBlockEntity source;
        ItemStack alias;

        Trial(ServerLevel w, int id) {
            this.w = w;
            this.id = id;
            p = position(id);
            sourcePos = p.above();
            lockPos = p.east();
            put(w, p.below(), Blocks.BARREL);
            put(w, sourcePos, Blocks.BARREL);
            put(w, p, Blocks.HOPPER);
            hopper = requireEntity(w, p, HopperBlockEntity.class);
            output = requireEntity(w, p.below(), BarrelBlockEntity.class);
            source = requireEntity(w, sourcePos, BarrelBlockEntity.class);
            check(w.getBlockState(p).getValue(HopperBlock.FACING) == Direction.DOWN,
                  "hopper must face down");
            checkEnabled(true);
            check(source.getLootTable() == null && output.getLootTable() == null
                  && hopper.getLootTable() == null, "unexpected initial loot table");

            if (id == 3 || id == 4) {
                alias = cobble();
                source.setItem(LAST_SLOT, alias);
                check(source.getItem(LAST_SLOT) == alias && alias.getCount() == 1,
                      "alias not retained on insertion: " + id);
                alias.shrink(1);
                checkEmptyAlias();
            }
            Fast65.bind(w, p, hopper);
        }

        void checkEnabled(boolean enabled) {
            check(w.getBlockState(p).getValue(HopperBlock.ENABLED) == enabled,
                  "unexpected hopper enabled state: " + id);
        }

        void checkEmptyAlias() {
            check(source.getLootTable() == null && alias != null && alias != ItemStack.EMPTY
                  && alias.isEmpty() && alias.getCount() == 0
                  && source.getItem(LAST_SLOT) == alias, "empty alias precondition: " + id);
        }

        void growAlias() {
            checkEmptyAlias();
            alias.grow(1);
            check(source.getItem(LAST_SLOT) == alias && !alias.isEmpty()
                  && alias.getCount() == 1 && alias.is(Items.COBBLESTONE)
                  && alias.getComponentsPatch().isEmpty(), "alias growth: " + id);
        }

        void beforeStep(int step) {
            if (step == 5 && id == 5) {
                check(w.getBlockState(lockPos).is(Blocks.REDSTONE_BLOCK), "missing lock");
                check(w.setBlockAndUpdate(lockPos, Blocks.AIR.defaultBlockState()), "remove lock");
                checkEnabled(true);
            }
            if (step != 2) return;

            switch (id) {
                case 0, 4 -> { }
                case 1 -> source.setItem(0, cobble());
                case 2 -> source.setItem(LAST_SLOT, cobble());
                case 3 -> growAlias();
                case 5 -> {
                    put(w, lockPos, Blocks.REDSTONE_BLOCK);
                    checkEnabled(false);
                    source.setItem(LAST_SLOT, cobble());
                }
                case 6 -> {
                    BarrelBlockEntity old = source;
                    check(old.getLootTable() == null && total(old) == 0, "old source not empty");
                    check(w.setBlockAndUpdate(sourcePos, Blocks.AIR.defaultBlockState()),
                          "detach source");
                    check(old.isRemoved(), "old source still attached");
                    put(w, sourcePos, Blocks.BARREL);
                    source = requireEntity(w, sourcePos, BarrelBlockEntity.class);
                    check(source != old && source.getLootTable() == null, "replacement source");
                    source.setItem(LAST_SLOT, cobble());
                }
                case 7 -> {
                    check(source.getLootTable() == null && total(source) == 0, "loot source not empty");
                    source.setLootTable(BuiltInLootTables.EMPTY);
                    check(BuiltInLootTables.EMPTY.equals(source.getLootTable()), "loot flag not set");
                }
                case 8 -> HopperBlockEntity.entityInside(w, p, w.getBlockState(p),
                    new ItemEntity(w, p.getX() + .5, p.getY() + .8, p.getZ() + .5, cobble()), hopper);
                default -> throw new AssertionError(id);
            }
        }

        void sample(int step, StringBuilder log) {
            check(w.getBlockEntity(p) == hopper && w.getBlockEntity(p.below()) == output
                  && w.getBlockEntity(sourcePos) == source, "unexpected block entity change: " + id);
            checkEnabled(id != 5 || step < 2 || step >= 5);
            if ((id == 3 && step < 2) || (id == 4 && step <= 2)) checkEmptyAlias();

            // Inventory access can unpack loot, so never inspect a flagged inventory.
            boolean loot = source.getLootTable() != null;
            int sourceTotal = loot ? -1 : total(source);
            check(hopper.getLootTable() == null && output.getLootTable() == null,
                  "unexpected hopper or output loot flag: " + id);
            int hopperTotal = total(hopper);
            int outTotal = total(output);
            int cool = ((research.guard.Cool65) hopper).chronon$cool();
            int skips = Fast65.count(hopper);
            log.append(step).append(',').append(id).append(',').append(sourceTotal).append(',')
               .append(hopperTotal).append(',').append(outTotal).append(',').append(cool).append(',')
               .append(hopper.getLastUpdateTime()).append(',').append(w.getGameTime()).append(',')
               .append(loot ? 1 : 0).append(',').append(skips).append('\n');
        }
    }

    private void before(ServerTickEvent.Pre event) {
        if (done) return;
        ++age;
        if (age == 1) {
            world = event.getServer().overworld();
            Set<Long> forced = new HashSet<>();
            for (int id = 0; id < STATIONS; id++) {
                BlockPos p = position(id);
                int cx = p.getX() >> 4;
                int cz = p.getZ() >> 4;
                long key = ((long) cx << 32) | (cz & 0xffffffffL);
                if (forced.add(key)) world.setChunkForced(cx, cz, true);
            }
        }
        if (age < START) return;
        int step = age - START;
        check(step == nextStep && step <= LAST_STEP, "unexpected Pre step");
        if (step == 0) {
            check(trials.isEmpty(), "already initialized");
            for (int id = 0; id < STATIONS; id++) {
                BlockPos p = position(id);
                check(world.isEmptyBlock(p) && world.isEmptyBlock(p.below())
                      && world.isEmptyBlock(p.above()) && world.isEmptyBlock(p.east()),
                      "station must start in air: " + id);
            }
            for (int id = 0; id < STATIONS; id++) trials.add(new Trial(world, id));
        }
        for (Trial trial : trials) trial.beforeStep(step);
    }

    private void after(ServerTickEvent.Post event) {
        if (done || age < START) return;
        int step = age - START;
        check(step == nextStep && trials.size() == STATIONS, "unexpected Post step");
        for (Trial trial : trials) trial.sample(step, log);
        if (step == 2) trials.get(4).growAlias();
        ++nextStep;
        if (step == LAST_STEP) {
            try {
                Files.writeString(Path.of("line.csv"), log);
            } catch (IOException ex) {
                throw new UncheckedIOException(ex);
            }
            done = true;
            System.out.println("LINE48_OK 1 3");
            event.getServer().halt(false);
        }
    }
}
