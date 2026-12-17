package example.line;

import java.util.function.Supplier;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.HolderLookup;
import net.minecraft.core.NonNullList;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.world.Container;
import net.minecraft.world.ContainerHelper;
import net.minecraft.world.Containers;
import net.minecraft.world.WorldlyContainer;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.BlockItem;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.EntityBlock;
import net.minecraft.world.level.block.entity.BarrelBlockEntity;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.entity.BlockEntityTicker;
import net.minecraft.world.level.block.entity.BlockEntityType;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.material.PushReaction;
import net.neoforged.bus.api.Event;
import net.neoforged.bus.api.ICancellableEvent;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.fml.common.Mod;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.registries.DeferredRegister;

/** One plain cobblestone becomes one stone after eight powered block-entity ticks. */
@Mod(StonePress.ID)
public final class StonePress {
    public static final String ID = "stone_line";
    private static final DeferredRegister<Block> BLOCKS = DeferredRegister.create(BuiltInRegistries.BLOCK, ID);
    private static final DeferredRegister<Item> ITEMS = DeferredRegister.create(BuiltInRegistries.ITEM, ID);
    private static final DeferredRegister<BlockEntityType<?>> TYPES =
            DeferredRegister.create(BuiltInRegistries.BLOCK_ENTITY_TYPE, ID);
    public static final Supplier<Block> PRESS = BLOCKS.register("press", PressBlock::new);
    public static final Supplier<BlockEntityType<Machine>> TYPE = TYPES.register("press",
            () -> BlockEntityType.Builder.of(Machine::new, PRESS.get()).build(null));

    public StonePress(IEventBus bus) {
        ITEMS.register("press", () -> new BlockItem(PRESS.get(), new Item.Properties()));
        BLOCKS.register(bus);
        ITEMS.register(bus);
        TYPES.register(bus);
    }

    /** Posted while the input is still present. Cancellation keeps the completed work pending. */
    public static final class Before extends Event implements ICancellableEvent {
        public final Machine machine;
        private Before(Machine machine) { this.machine = machine; }
    }

    /** Emitted once after updating both inventories and resetting progress. */
    public static final class Finished extends Event {
        public final Machine machine;
        private Finished(Machine machine) { this.machine = machine; }
    }

    private static final class PressBlock extends Block implements EntityBlock {
        PressBlock() { super(Properties.of().strength(3.5F).pushReaction(PushReaction.BLOCK)); }

        @Override public BlockEntity newBlockEntity(BlockPos pos, BlockState state) {
            return new Machine(pos, state);
        }

        @Override public <T extends BlockEntity> BlockEntityTicker<T> getTicker(
                Level level, BlockState state, BlockEntityType<T> type) {
            if (level.isClientSide || type != TYPE.get()) return null;
            return (world, pos, block, entity) -> ((Machine)entity).advance(world, pos);
        }

        @Override protected void onRemove(BlockState old, Level level, BlockPos pos, BlockState next, boolean moving) {
            if (!level.isClientSide && !old.is(next.getBlock()) && level.getBlockEntity(pos) instanceof Machine m)
                Containers.dropContents(level, pos, m);
            super.onRemove(old, level, pos, next, moving);
        }
    }

    public static final class Machine extends BlockEntity implements WorldlyContainer {
        private final NonNullList<ItemStack> input = NonNullList.withSize(1, ItemStack.EMPTY);
        private int progress;

        private Machine(BlockPos pos, BlockState state) {
            super(TYPE.get(), pos, state);
        }

        public int progress() { return progress; }

        private static boolean plain(ItemStack stack, Item type) {
            return stack.is(type) && stack.getComponentsPatch().isEmpty();
        }

        private static int room(BarrelBlockEntity barrel) {
            for (int i = 0; i < barrel.getContainerSize(); i++) {
                ItemStack s = barrel.getItem(i);
                if (s.isEmpty() || (plain(s, Items.STONE) && s.getCount() < barrel.getMaxStackSize(s))) return i;
            }
            return -1;
        }

        private void advance(Level level, BlockPos pos) {
            if (!level.hasNeighborSignal(pos) || !plain(input.get(0), Items.COBBLESTONE)) return;
            if (progress < 8) {
                progress++;
                setChanged();
            }
            if (progress < 8) return;
            if (!(level.getBlockEntity(pos.below()) instanceof BarrelBlockEntity barrel) || room(barrel) < 0) return;
            Before event = NeoForge.EVENT_BUS.post(new Before(this));
            if (event.isCanceled()) return;
            // A listener may have removed the machine, the input, power, or the available space.
            if (isRemoved() || level.getBlockEntity(pos) != this || !level.hasNeighborSignal(pos)
                    || progress != 8 || !plain(input.get(0), Items.COBBLESTONE)
                    || barrel.isRemoved() || level.getBlockEntity(pos.below()) != barrel) return;
            int slot = room(barrel);
            if (slot < 0) return;
            int count = barrel.getItem(slot).getCount() + 1;
            input.get(0).shrink(1);
            progress = 0;
            barrel.setItem(slot, new ItemStack(Items.STONE, count));
            barrel.setChanged();
            setChanged();
            NeoForge.EVENT_BUS.post(new Finished(this));
        }

        @Override protected void saveAdditional(CompoundTag tag, HolderLookup.Provider lookup) {
            super.saveAdditional(tag, lookup);
            tag.putInt("Work", progress);
            ContainerHelper.saveAllItems(tag, input, lookup);
        }

        @Override protected void loadAdditional(CompoundTag tag, HolderLookup.Provider lookup) {
            super.loadAdditional(tag, lookup);
            input.clear();
            ContainerHelper.loadAllItems(tag, input, lookup);
            progress = tag.getInt("Work");
            if (progress < 0 || progress > 8 || (isEmpty() && progress != 0))
                throw new IllegalStateException("invalid press work");
        }

        @Override public int getContainerSize() { return 1; }
        @Override public boolean isEmpty() { return input.get(0).isEmpty(); }
        @Override public ItemStack getItem(int slot) { return input.get(slot); }
        @Override public boolean canPlaceItem(int slot, ItemStack s) {
            return slot == 0 && plain(s, Items.COBBLESTONE);
        }
        @Override public int[] getSlotsForFace(Direction side) {
            return side == Direction.UP ? new int[]{0} : new int[0];
        }
        @Override public boolean canPlaceItemThroughFace(int slot, ItemStack s, Direction side) {
            return side == Direction.UP && canPlaceItem(slot, s);
        }
        @Override public boolean canTakeItemThroughFace(int slot, ItemStack s, Direction side) { return false; }
        @Override public ItemStack removeItem(int slot, int count) {
            ItemStack part = ContainerHelper.removeItem(input, slot, count);
            if (!part.isEmpty()) {
                if (isEmpty()) progress = 0;
                setChanged();
            }
            return part;
        }
        @Override public ItemStack removeItemNoUpdate(int slot) {
            ItemStack part = ContainerHelper.takeItem(input, slot);
            if (isEmpty()) progress = 0;
            return part;
        }
        @Override public void setItem(int slot, ItemStack stack) {
            if (!stack.isEmpty() && !canPlaceItem(slot, stack)) throw new IllegalArgumentException("plain cobblestone only");
            if (stack.isEmpty() || isEmpty()) progress = 0;
            input.set(slot, stack);
            setChanged();
        }
        @Override public boolean stillValid(Player player) { return Container.stillValidBlockEntity(this, player); }
        @Override public void clearContent() { setItem(0, ItemStack.EMPTY); }
    }
}
