package research.line;

import java.io.*;
import java.nio.file.*;
import java.util.*;
import net.minecraft.core.*;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.item.*;
import net.minecraft.world.level.block.*;
import net.minecraft.world.level.block.entity.*;
import net.neoforged.fml.common.Mod;
import net.neoforged.neoforge.capabilities.*;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.event.tick.ServerTickEvent;
import net.neoforged.neoforge.items.*;
import net.neoforged.neoforge.items.wrapper.InvWrapper;

/** Shadow policies only. Every transfer goes through the real NeoForge hook. */
@Mod("line_probe")
public final class Cache54 {
    static final String[] CASES={"unchanged","first","last","dirty","handler","alias_control","grow",
                                "replace","detach","two"};
    static final StringBuilder log=new StringBuilder(
        "op,delay,age,before,notifications,same_barrel,same_cap,same_slots,old_mask,mask,slot0,slot26,current,result,taken,rest0,rest26\n");
    final List<Trial> trials=new ArrayList<>();
    int age;

    static void check(boolean ok,String cause) { if (!ok) throw new AssertionError(cause); }

    public Cache54() { NeoForge.EVENT_BUS.addListener(this::before); }

    static void put(ServerLevel w,BlockPos pos,Block block) {
        check(w.isEmptyBlock(pos) && w.setBlockAndUpdate(pos,block.defaultBlockState()),"placement");
    }

    static String item(ItemStack s) {
        if (s.isEmpty()) return "empty";
        check(s.getCount()==1 && s.getComponentsPatch().isEmpty(),"unexpected stack");
        if (s.is(Items.COBBLESTONE)) return "raw";
        if (s.is(Items.STONE)) return "stone";
        throw new AssertionError("unexpected item");
    }

    static String result(Boolean taken) { return taken==null?"absent":taken?"taken":"empty"; }

    static final class Trial {
        final ServerLevel world;
        final BlockPos source;
        final String op;
        final int delay;
        final HopperBlockEntity hopper;
        final BarrelBlockEntity initial;
        final BlockCapabilityCache<IItemHandler,Direction> cache;
        final ItemStack[] slots=new ItemStack[27];
        IItemHandler first;
        int invalidations;
        int oldMask;
        String prior;

        Trial(ServerLevel w,BlockPos p,String name,int delay) {
            this.world=w;
            this.op=name;
            this.delay=delay;
            this.source=p.above();
            put(w,p,Blocks.HOPPER);
            put(w,source,Blocks.BARREL);
            put(w,p.east(),Blocks.REDSTONE_BLOCK);
            initial=(BarrelBlockEntity)w.getBlockEntity(source);
            hopper=(HopperBlockEntity)w.getBlockEntity(p);
            check(!hopper.getBlockState().getValue(HopperBlock.ENABLED),"hopper must be locked");
            cache=BlockCapabilityCache.create(Capabilities.ItemHandler.BLOCK,w,source,Direction.DOWN,
                                              () -> !hopper.isRemoved(),() -> invalidations++);
            if (name.equals("grow") || name.equals("alias_control")) {
                ItemStack alias=new ItemStack(Items.COBBLESTONE);
                initial.setItem(26,alias);
                alias.shrink(1);
                check(initial.getItem(26)==alias && alias.isEmpty(),"alias precondition");
            }
        }

        void sample() {
            first=cache.getCapability();
            check(first!=null && first.getClass()==InvWrapper.class &&
                  ((InvWrapper)first).getInv()==initial,"unexpected capability");
            for (int i=0;i<27;i++) {
                slots[i]=initial.getItem(i);
                if (slots[i]!=ItemStack.EMPTY) oldMask|=1<<i;
            }
            prior=result(VanillaInventoryCodeHooks.extractHook(world,hopper));
            check(prior.equals("empty") && initial.isEmpty() && hopper.isEmpty(),"first lookup");
            invalidations=0;
        }

        void mutate() {
            var raw=new ItemStack(Items.COBBLESTONE);
            switch(op) {
                case "first" -> initial.setItem(0,raw);
                case "last" -> initial.setItem(26,raw);
                case "dirty" -> { initial.setItem(26,raw); initial.setChanged(); }
                case "handler" -> check(first.insertItem(26,raw,false).isEmpty(),"insert");
                case "grow" -> slots[26].grow(1);
                case "replace","detach" -> {
                    check(world.setBlockAndUpdate(source,Blocks.AIR.defaultBlockState()),"detach");
                    if (op.equals("replace")) {
                        put(world,source,Blocks.BARREL);
                        ((BarrelBlockEntity)world.getBlockEntity(source)).setItem(26,raw);
                    }
                }
                case "two" -> {
                    initial.setItem(26,raw);
                    initial.setItem(0,new ItemStack(Items.STONE));
                }
                case "unchanged","alias_control" -> { }
                default -> throw new AssertionError(op);
            }
        }

        void observe(int age) {
            check(hopper.isEmpty() && !hopper.getBlockState().getValue(HopperBlock.ENABLED),"unexpected natural pull");
            BarrelBlockEntity now=(BarrelBlockEntity)world.getBlockEntity(source);
            var cap=cache.getCapability();
            check(now==null ? cap==null : cap!=null && cap.getClass()==InvWrapper.class &&
                  ((InvWrapper)cap).getInv()==now && now.getLootTable()==null,"observed capability");
            boolean same=now!=null;
            int mask=now==null?-1:0;
            if (same) for (int i=0;i<27;i++) {
                var stack=now.getItem(i);
                same&=slots[i]==stack;
                if (stack!=ItemStack.EMPTY) mask|=1<<i;
            }
            int notifications=invalidations;
            String a=now==null?"-":item(now.getItem(0)),b=now==null?"-":item(now.getItem(26));
            String current=now==null?"absent":now.isEmpty()?"empty":"stocked";
            String observed=result(VanillaInventoryCodeHooks.extractHook(world,hopper));
            String taken=item(hopper.getItem(0));
            for (int i=1;i<hopper.getContainerSize();i++) check(hopper.getItem(i).isEmpty(),"hopper slot");
            if (now!=null) for (int i=1;i<26;i++) check(now.getItem(i).isEmpty(),"source slot");
            log.append(String.join(",",op,""+delay,""+age,prior,""+notifications,
                now==initial?"1":"0",cap==first?"1":"0",same?"1":"0",""+oldMask,""+mask,a,b,current,observed,taken,
                now==null?"-":item(now.getItem(0)),now==null?"-":item(now.getItem(26)))).append('\n');
        }
    }

    void before(ServerTickEvent.Pre event) {
        if (++age==40) {
            var world=event.getServer().overworld();
            for (int d=0;d<=1;d++)
                for (int i=0;i<CASES.length;i++)
                    trials.add(new Trial(world,new BlockPos(5+4*i,5,5+6*d),CASES[i],d));
        }
        if (age==41) {
            for (Trial t:trials) { t.sample(); t.mutate(); }
        }
        if (age==41 || age==42) for (Trial t:trials) if (age==41+t.delay) t.observe(age);
        if (age==42) {
            try { Files.writeString(Path.of("line.csv"),log); }
            catch (IOException ex) { throw new UncheckedIOException(ex); }
            System.out.println("LINE48_OK 1 3");
            event.getServer().halt(false);
        }
    }
}
