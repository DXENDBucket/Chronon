package research.line;

import java.io.IOException;
import java.nio.file.*;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.block.entity.BarrelBlockEntity;
import net.neoforged.neoforge.items.wrapper.InvWrapper;

public final class Pull52 {
    static final StringBuilder log=new StringBuilder(
        "tick,tickers,pulls,vanilla,simulated,hits,commit,moved,other,order_error,clocked,span_ns,adjacent_ns\n");
    static int ticks,pulls,vanilla,simulated,hits,commit,moved,other,errors,clocked;
    static int next;
    static boolean inside;
    static long start,span,adjacent;
    static void reset() {
        ticks=pulls=vanilla=simulated=hits=commit=moved=other=errors=clocked=0;
        span=adjacent=0;
    }

    public static void tick() { if (Bench49.active) ticks++; }
    public static void begin() {
        if (!Bench49.active) return;
        Bench49.check(!inside,"nested pull");
        inside=true;
        next=0;
        pulls++;
    }
    public static void fallback() { if (inside) vanilla++; }
    public static void extracted(InvWrapper handler,int slot,int count,boolean simulate,ItemStack result) {
        if (!inside) return;
        if (handler.getClass()!=InvWrapper.class || handler.getInv().getClass()!=BarrelBlockEntity.class
                || count!=1) other++;
        if (simulate) {
            if (slot!=next++) errors++;
            simulated++;
            if (!result.isEmpty()) hits++;
        } else {
            if (slot!=next-1 || result.getCount()!=1) errors++;
            commit++;
        }
    }
    public static void end(boolean taken) {
        if (!Bench49.active) return;
        Bench49.check(inside,"missing pull");
        if (taken) moved++;
        inside=false;
    }

    public static void startClock() {
        if (!Bench49.active) return;
        Bench49.check(!inside,"nested timer");
        inside=true;
        long a=System.nanoTime();
        long b=System.nanoTime();
        adjacent+=b-a;
        start=System.nanoTime();
    }
    public static void stopClock() {
        if (!Bench49.active) return;
        long end=System.nanoTime();
        Bench49.check(inside,"missing timer");
        span+=end-start;
        clocked++;
        inside=false;
    }

    static void finishTick() {
        Bench49.check(!inside,"unfinished pull");
        log.append(Bench49.age);
        for (long n:new long[]{ticks,pulls,vanilla,simulated,hits,commit,moved,other,errors,clocked,span,adjacent})
            log.append(',').append(n);
        log.append('\n');
    }

    static void finish() throws IOException { Files.writeString(Path.of("pull.csv"),log); }
}
