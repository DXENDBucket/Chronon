package research.line;

import java.io.IOException;
import java.nio.file.Path;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.NbtIo;
import net.minecraft.world.item.ItemStack;
import static research.line.Bench49.*;

/** Exercise a real inventory escape during a delivery and keep old saves outstanding across it. */
final class Borrow141 {
    static CompoundTag snapshot=new CompoundTag();
    private static ItemStack old;
    static void before() {
        if (step!=544 || attempts!=live/2) return;
        save("current",0);
        save("waiting",attempts);
        check(Sink141.active()==PACKED,"prior to escape");
        old=out[attempts].getItem(1);
        check(!Sink141.active() && old.getCount()==2,"release at split");
        check(out[0].getItem(1).getCount()==3 && out[attempts-1].getItem(1).getCount()==3
                && out[live-1].getItem(1).getCount()==2,"published prefix");
        save("restored",attempts);
    }
    static void after() {
        if (step==528 && made==1) {
            save("new",0);
            save("past",1);
        }
        if (step==544 && made==live/2+1) {
            var now=out[made-1].getItem(1);
            check(now!=old && old.getCount()==2 && now.getCount()==3,"replacement");
            old.grow(1);
            old.grow(1);
            check(now.getCount()==3,"detached stack");
            save("replaced",made-1);
        }
    }
    static void save(String key,int index) {
        var b=out[index];
        snapshot.put(key,b.saveWithoutMetadata(b.getLevel().registryAccess()));
    }
    static void finish() throws IOException {
        check(snapshot.size()==6 && old.getCount()==4,"coverage");
        save("final",live/2);
        NbtIo.writeCompressed(snapshot,Path.of("boundary.dat"));
    }
}
