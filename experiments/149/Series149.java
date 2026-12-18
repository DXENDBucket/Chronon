package research.line;

import example.line.StonePress;
import java.lang.invoke.*;
import net.minecraft.world.item.*;
import net.minecraft.world.level.Level;
import net.neoforged.neoforge.common.NeoForge;
import static research.line.Bench49.*;

/** Closed, synchronous Stone Line only. Every subscriber in this fixture is read-only, with no stack aliases. */
final class Series149 {
    private static MethodHandle constructor(Class<?> event) {
        try {
            return MethodHandles.privateLookupIn(event,MethodHandles.lookup()).findConstructor(event,
                    MethodType.methodType(void.class,StonePress.Machine.class));
        } catch (ReflectiveOperationException e) { throw new ExceptionInInitializerError(e); }
    }
    private static final MethodHandle BEFORE=constructor(StonePress.Before.class);
    private static final MethodHandle FINISH=constructor(StonePress.Finished.class);
    static int moved,marks,views;
    static final net.minecraft.nbt.CompoundTag cuts=new net.minecraft.nbt.CompoundTag();

    static void capture(int i,boolean done) {
        if (!CAPTURE149 || i!=live/2 || !switch (step) {
            case 16,496,504,512,520,528,1024,1032 -> true;
            default -> false;
        }) return;
        var lookup=machines[i].getLevel().registryAccess();
        for (int j=i-1;j<=i+1;j++) {
            String key=step+"_"+(done?1:0)+"_"+(j-i)+"_";
            cuts.put(key+"press",machines[j].saveWithoutMetadata(lookup));
            cuts.put(key+"pipe",hoppers[j].saveWithoutMetadata(lookup));
            cuts.put(key+"raw",in[j].saveWithoutMetadata(lookup));
            cuts.put(key+"sink",out[j].saveWithoutMetadata(lookup));
        }
    }
    private static int width;

    static void init(int columns) {
        width=columns;
        check(live%(columns*8)==0,"incomplete rectangle");
    }

    static void begin() { moved=marks=views=0; }

    static boolean run(Level level) {
        if (!SERIES || !Phase103.serving || !Sink141.active() || !Epoch67.live()
                || in[0].getItem(0).getCount()<=1) return false;
        check(Phase103.WIDTH==live && !Phase103.blocked && Phase103.next==0,"one cohort");
        long time=level.getGameTime();
        int stock=in[0].getItem(0).getCount();
        for (int i=0;i<live;i++) {
            var machine=machines[i];
            Phase103.next=i;
            ItemStack input;
            Phase103.internal=true;
            try { input=machine.getItem(0); }
            finally { Phase103.internal=false; }
            var raw=in[i].getItem(0);
            check(input.getCount()==1 && input.is(Items.COBBLESTONE) && raw.getCount()==stock
                  && raw.is(Items.COBBLESTONE) && raw!=input,"private plain inputs");
            var progress=(Phase103.Press)(Object)machine;
            progress.chronon$work(8);
            // Only the first dirty touch of each chunk can change its flag in this non-reentrant dispatch.
            if (i<width*DEPTH149 && (i%width)%8==0 && (i/width)%8==0) {
                Fuse97.mark(level,pos[i]);
                marks++;
            }
            try {
                var event=(StonePress.Before)BEFORE.invokeExact(machine);
                NeoForge.EVENT_BUS.post(event);
                check(!event.isCanceled() && Epoch67.live() && Sink141.active(),"unsealed Before");
                input.shrink(1);
                progress.chronon$work(0);
                Sink141.produce(i);
                NeoForge.EVENT_BUS.post((StonePress.Finished)FINISH.invokeExact(machine));
                check(Epoch67.live() && Sink141.active(),"unsealed Finished");
            } catch (Throwable e) { throw new IllegalStateException("no retry at "+i,e); }
            // No observer between the two hopper transfers. The single identical item stays in the hopper.
            input.setCount(1);
            raw.shrink(1);
            ((Pipe100)(Object)hoppers[i]).chronon$step(time,8);
            moved++;
        }
        check(moved==live && Sink141.products==live,"partial series");
        return true;
    }

    static void inspect(int i,boolean finished) {
        if (i!=0 && i!=live/2 && i!=live-1) return;
        var m=machines[i];
        int current=step/8-2;
        int before=step>=phase.length()-9?0:64-((step/8)%64);
        int pipe=step==phase.length()-1?0:1;
        long now=m.getLevel().getGameTime();
        check(m.progress()==(finished?0:8) && m.isEmpty()==finished,"real press");
        check(in[i].getItem(0).getCount()==before && hoppers[i].getItem(0).getCount()==pipe
              && hoppers[i].getLastUpdateTime()==now-1,"unmoved");
        check(Sink141.total(i)==current+(finished?1:0),"current output");
        if (i>0) {
            check(hoppers[i-1].getLastUpdateTime()==now && machines[i-1].isEmpty()==(pipe==0)
                  && in[i-1].getItem(0).getCount()==Math.max(0,before-1)
                  && hoppers[i-1].getItem(0).getCount()==(before==0?0:1),"previous line");
        }
        if (i+1<live) check(!machines[i+1].isEmpty() && in[i+1].getItem(0).getCount()==before
                  && hoppers[i+1].getLastUpdateTime()==now-1,"future line");
        capture(i,finished);
        views++;
    }
}
