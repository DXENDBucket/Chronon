package research.line;

import example.line.StonePress;
import net.minecraft.core.BlockPos;
import net.minecraft.world.level.Level;

/** A generation covers only one immutable plateau, never a live dynamic world. */
public final class Lifetime64 {
    private static Object epoch;
    private static Level world;
    public static boolean field;
    public static void clear() {
        epoch=null;
        world=null;
        Closed60.clear();
    }
    public static boolean approve(Level w,BlockPos[] positions,int n) {
        clear();
        if (!Closed60.approve(w,positions,n)) return false;
        long stamp=System.nanoTime();
        Object next=new Object();
        for (int i=0;i<n;i++) {
            var entity=w.getBlockEntity(positions[i]);
            if (!(entity instanceof Stamp64 machine)) throw new AssertionError("missing tag field");
            machine.chronon$tag(next);
        }
        world=w;
        epoch=next;
        System.out.println("TAG64 "+n+" "+(System.nanoTime()-stamp));
        return true;
    }
    public static boolean enabled(StonePress.Machine m) {
        return epoch!=null && ((Stamp64)(Object)m).chronon$tag()==epoch && world==m.getLevel();
    }
    public static void select(char label) {
        field=label=='C';
        Gate61.select(switch(label) { case 'Q' -> 'B'; case 'B' -> 'C'; default -> label; });
    }
    private Lifetime64() {}
}
