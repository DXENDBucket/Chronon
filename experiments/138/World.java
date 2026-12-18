package chronon.host;

import net.minecraft.commands.Commands;
import net.minecraft.core.BlockPos;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.MinecraftServer;
import net.minecraft.world.item.*;
import net.minecraft.world.level.block.entity.BarrelBlockEntity;

/** Same binary surface used by the providers, implemented here through typed game calls. */
public final class World {
    private final MinecraftServer server;
    private final Gate gate;

    World(MinecraftServer server,Gate gate) {
        this.server=server;
        this.gate=gate;
        check();
    }

    private void check() {
        if (!server.isSameThread()) throw new IllegalStateException("thread");
    }
    public Gate gate() { check(); return gate; }
    public long time() { check(); return server.overworld().getGameTime(); }

    public void command(String name,Runnable action) {
        check();
        var dispatcher=server.getCommands().getDispatcher();
        if (dispatcher.getRoot().getChild(name)!=null) throw new IllegalArgumentException(name);
        dispatcher.register(Commands.literal(name).requires(s->s.hasPermission(4))
            .executes(c->{ check(); action.run(); return 1; }));
    }
    public long read(String name) {
        check();
        return server.getCommandStorage().get(ResourceLocation.parse(name)).getLong("phase");
    }
    public void store(String name,long value) {
        check();
        var key=ResourceLocation.parse(name);
        var storage=server.getCommandStorage();
        var tag=storage.get(key).copy();
        tag.putLong("phase",value);
        storage.set(key,tag);
    }
    public Ports ports() {
        check();
        return new Ports() {
            final BlockPos[] pos=new BlockPos[8];
            final BarrelBlockEntity[] in=new BarrelBlockEntity[8],out=new BarrelBlockEntity[8];
            {
                var level=server.overworld();
                for (int i=0;i<8;i++) {
                    var p=pos[i]=new BlockPos(2+3*(i%4),5,2+3*(i/4));
                    if (!level.isLoaded(p) || !(level.getBlockEntity(p) instanceof BarrelBlockEntity a)
                            || !(level.getBlockEntity(p.below()) instanceof BarrelBlockEntity b))
                        throw new IllegalStateException("layout");
                    in[i]=a;
                    out[i]=b;
                }
            }
            private int count(ItemStack stack,Item item) {
                check();
                if (stack.isEmpty()) return 0;
                if (!stack.is(item) || !stack.getComponentsPatch().isEmpty()) throw new IllegalStateException("item");
                return stack.getCount();
            }
            public int input(int i) { check(); return count(in[i].getItem(0),Items.COBBLESTONE); }
            public int output(int i) { check(); return count(out[i].getItem(0),Items.STONE); }
            public boolean powered(int i) { check(); return server.overworld().hasNeighborSignal(pos[i]); }
            private void change(BarrelBlockEntity box,Item item,int n) {
                check();
                if (n<0 || n>64) throw new IllegalArgumentException("count");
                box.setItem(0,n==0?ItemStack.EMPTY:new ItemStack(item,n));
                box.setChanged();
            }
            public void replaceInput(int i,int n) { change(in[i],Items.COBBLESTONE,n); }
            public void replaceOutput(int i,int n) { change(out[i],Items.STONE,n); }
            public void swapReserve(int i,boolean full) {
                check();
                int from=full?1:0;
                var box=out[i];
                var stack=box.getItem(from);
                if (count(stack,Items.STONE)!=64 || !box.getItem(1-from).isEmpty())
                    throw new IllegalStateException("reserve");
                box.setItem(from,ItemStack.EMPTY);
                box.setItem(1-from,stack);
                box.setChanged();
            }
        };
    }
}
