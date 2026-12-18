package research.guard;

import net.minecraft.network.chat.Component;
import net.minecraft.world.level.block.entity.BaseContainerBlockEntity;
import org.spongepowered.asm.mixin.*;
import research.line.Packed157;

@Mixin(BaseContainerBlockEntity.class)
abstract class Name163 implements Packed157.TestName {
    @Shadow private Component name;
    @Override public void chronon$name(Component value) { name=value; }
}
