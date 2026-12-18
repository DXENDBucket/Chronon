package research.line;

import example.line.StonePress;
import net.minecraft.world.item.*;
import net.minecraft.world.level.Level;
import net.neoforged.neoforge.common.NeoForge;
import static research.line.Bench49.*;

/** The physical machine, pipe and raw barrel are private during a certified run.
 * Only the active lane can be empty between the two real event boundaries. */
public final class Stream152 {
    static boolean running,spent;
    static int reads,drained,batches;
    private static int stock;

    private static Tracked56 source(int i) {
        return ((Prefix118.Holder)(Object)in[i]).chronon$slots();
    }

    static void bind() {
        for (int i=0;i<live;i++) {
            var s=source(i);
            check(s!=null && s.lane==-1 && s.mask()==0 && in[i].getLootTable()==null,"input binding");
            s.lane=-2-i;
        }
    }

    static void begin() { reads=drained=batches=0; }

    public static boolean empty(StonePress.Machine m) {
        return running && spent && m==machines[Phase103.next];
    }

    static void sync(Tracked56 s) {
        if (stock==0 || s.lane>=-1) return;
        int i=-2-s.lane;
        check(i<live && source(i)==s,"source identity");
        var item=s.get(0);
        int n=stock-(running && i<Phase103.next?1:0);
        check(n>=1 && item.is(Items.COBBLESTONE) && item.getComponentsPatch().isEmpty(),"stock");
        item.setCount(n);
        reads++;
    }

    // When the remaining item will actually leave the source, hand every slot to the normal path.
    static void release() {
        if (stock==0) return;
        check(!running,"escape in read-only stream");
        for (int i=0;i<live;i++) sync(source(i));
        stock=0;
        drained+=live;
    }

    static boolean run(Level level) {
        if (!Phase103.serving || !Sink141.active() || !Epoch67.live()) return false;
        check(Phase103.WIDTH==live && !Phase103.blocked && Phase103.next==0,"one cohort");
        if (stock==1) { release(); return false; }
        if (stock==0) {
            // Re-certify equality once per actual refill, including the first one.
            int units=in[0].getItem(0).getCount();
            if (units<=1) return false;
            for (int i=0;i<live;i++) {
                var raw=in[i].getItem(0);
                var pipe=hoppers[i].getItem(0);
                ItemStack input;
                Phase103.internal=true;
                try { input=machines[i].getItem(0); }
                finally { Phase103.internal=false; }
                check(raw.getCount()==units && plain(raw) && pipe.getCount()==1 && plain(pipe)
                      && input.getCount()==1 && plain(input) && pipe!=input && raw!=pipe && raw!=input,
                      "stock admission");
            }
            stock=units;
            batches++;
        }
        running=true;
        for (int i=0;i<live;i++) {
            Phase103.next=i;
            var m=machines[i];
            if (i<32*DEPTH149 && i%8==0 && (i/32)%8==0) {
                Fuse97.mark(level,pos[i]);
                Series149.marks++;
            }
            try {
                var event=(StonePress.Before)Series149.BEFORE.invokeExact(m);
                NeoForge.EVENT_BUS.post(event);
                check(!event.isCanceled() && Epoch67.live() && Sink141.active(),"unsealed Before");
                spent=true;
                Sink141.produce(i);
                NeoForge.EVENT_BUS.post((StonePress.Finished)Series149.FINISH.invokeExact(m));
                check(Epoch67.live() && Sink141.active(),"unsealed Finished");
                spent=false;
                Series149.moved++;
            } catch (Throwable e) { throw new IllegalStateException("no retry at "+i,e); }
        }
        stock--;
        running=false;
        check(Series149.moved==live && Sink141.products==live,"partial series");
        return true;
    }

    private static boolean plain(ItemStack item) {
        return item.is(Items.COBBLESTONE) && item.getComponentsPatch().isEmpty();
    }
}
