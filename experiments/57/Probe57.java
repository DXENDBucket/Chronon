package research.line;

import java.io.*;
import java.nio.file.*;
import net.minecraft.core.*;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.item.*;
import net.minecraft.world.level.block.*;
import net.minecraft.world.level.block.entity.*;
import net.neoforged.fml.common.Mod;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.event.tick.ServerTickEvent;
import net.neoforged.neoforge.items.VanillaInventoryCodeHooks;

@Mod("line_probe")
public final class Probe57 {
    static final StringBuilder log=new StringBuilder(
            "order,depth,op,slot,refs,stock,reads,skips,sim,commits,taken,post_refs,post_stock\n");
    static int reads,skips,sim,commits;
    static boolean active;
    int age;
    public Probe57() { NeoForge.EVENT_BUS.addListener(this::before); }
    static void check(boolean ok,String msg) { if (!ok) throw new AssertionError(msg); }
    public static void read() { reads++; }
    public static void skip() { skips++; }
    public static void operation(int slot,int count,boolean simulated,ItemStack result) {
        if (!active) return;
        check(count==1 && commits==0,"unexpected extraction");
        if (simulated) check(slot==sim++,"slot order");
        else {
            check(slot==sim-1 && result.getCount()==1,"commit order");
            commits++;
        }
    }
    static int scan(BarrelBlockEntity b,boolean refs) {
        int mask=0;
        for (int j=0;j<27;j++) {
            ItemStack s=b.getItem(j);
            if (!s.isEmpty()) check(s.is(Items.COBBLESTONE) && s.getCount()==1 && s.getComponentsPatch().isEmpty(),"stock");
            if (refs?s!=ItemStack.EMPTY:!s.isEmpty()) mask|=1<<j;
        }
        if (refs && b instanceof Proof56 p) check(mask==p.chronon$mask56(),"index mismatch");
        return mask;
    }
    static void pull(ServerLevel w,HopperBlockEntity h,BarrelBlockEntity b,int order,int depth,int slot,String op) {
        int refs=scan(b,true),stock=scan(b,false);
        check(h.isEmpty() && !h.getBlockState().getValue(HopperBlock.ENABLED),"destination");
        reads=skips=sim=commits=0;
        active=true;
        boolean taken=VanillaInventoryCodeHooks.extractHook(w,h);
        active=false;
        check(taken==(stock!=0) && taken==!h.isEmpty(),"transfer");
        if (taken) check(h.getItem(0).is(Items.COBBLESTONE) && h.getItem(0).getCount()==1
                && h.getItem(0).getComponentsPatch().isEmpty(),"wrong item");
        for (int j=1;j<h.getContainerSize();j++) check(h.getItem(j).isEmpty(),"duplicate");
        log.append(order).append(',').append(depth).append(',').append(op);
        for (int v:new int[]{slot,refs,stock,reads,skips,sim,commits,taken?1:0,scan(b,true),scan(b,false)})
            log.append(',').append(v);
        log.append('\n');
        h.clearContent();
    }
    static void run(ServerLevel w,int order) {
        var pos=new BlockPos(8+order*4,5,8);
        check(w.setBlockAndUpdate(pos,Blocks.HOPPER.defaultBlockState())
              && w.setBlockAndUpdate(pos.above(),Blocks.BARREL.defaultBlockState())
              && w.setBlockAndUpdate(pos.east(),Blocks.REDSTONE_BLOCK.defaultBlockState()),"placement");
        var b=(BarrelBlockEntity)w.getBlockEntity(pos.above());
        var h=(HopperBlockEntity)w.getBlockEntity(pos);
        pull(w,h,b,order,0,-1,"new");
        for (int d=1;d<=27;d++) {
            int slot=switch (order) { case 0 -> d-1; case 1 -> 27-d; default -> (13*d)%27; };
            b.setItem(slot,new ItemStack(Items.COBBLESTONE));
            pull(w,h,b,order,d,slot,"write");
            pull(w,h,b,order,d,-1,"empty");
            int mask=scan(b,true);
            int lo=Integer.numberOfTrailingZeros(mask),hi=31-Integer.numberOfLeadingZeros(mask);
            for (String op:new String[]{"low","high"}) {
                int index=op.equals("low")?lo:hi;
                var retained=b.getItem(index);
                check(retained!=ItemStack.EMPTY && retained.isEmpty(),"missing zero stack");
                retained.grow(1);
                check(b.getItem(index)==retained && !retained.isEmpty(),"growth");
                pull(w,h,b,order,d,index,op);
                pull(w,h,b,order,d,-1,op+"_empty");
            }
        }
        b.clearContent();
        pull(w,h,b,order,0,-1,"reset");
    }
    void before(ServerTickEvent.Pre event) {
        if (++age!=41) return;
        for (int order=0;order<3;order++) run(event.getServer().overworld(),order);
        try { Files.writeString(Path.of("line.csv"),log); }
        catch (IOException ex) { throw new UncheckedIOException(ex); }
        System.out.println("LINE48_OK 1 3");
        event.getServer().halt(false);
    }
}
