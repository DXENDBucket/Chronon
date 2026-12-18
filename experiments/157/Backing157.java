package research.guard;

import java.util.List;
import net.minecraft.nbt.*;
import org.spongepowered.asm.mixin.*;
import research.line.Packed157;

@Mixin(ListTag.class)
abstract class Backing157 implements Packed157.Binding {
    @Shadow @Final @Mutable private List<Tag> list;
    @Shadow private byte type;

    public void chronon$attach(List<Tag> value) {
        if (!list.isEmpty() || type!=0) throw new IllegalStateException("non-empty tag");
        list=value;
        type=Tag.TAG_COMPOUND;
    }
}
