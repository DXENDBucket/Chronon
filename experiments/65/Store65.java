package research.guard;

import net.minecraft.world.level.block.entity.*;
import org.spongepowered.asm.mixin.*;
import research.line.Link65;

@Mixin(HopperBlockEntity.class)
abstract class Store65 implements Link65 {
    @Unique private BarrelBlockEntity chronon$above;
    @Unique private int chronon$skips;
    public BarrelBlockEntity chronon$source() { return chronon$above; }
    public void chronon$source(BarrelBlockEntity source) { chronon$above=source; }
    public void chronon$record() { chronon$skips++; }
    public int chronon$total() { return chronon$skips; }
}
