package research.line;

import java.io.*;
import java.nio.file.*;
import java.util.*;
import net.minecraft.core.*;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.item.*;
import net.minecraft.world.level.block.*;
import net.minecraft.world.level.block.entity.*;
import net.minecraft.world.level.storage.loot.BuiltInLootTables;
import net.neoforged.fml.common.Mod;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.event.tick.ServerTickEvent;
import net.neoforged.neoforge.items.VanillaInventoryCodeHooks;
import research.guard.Access56;

@Mod("line_probe")
public final class Probe56 {
    static final String[] CASES={"empty","set","iterator","sub","swap","replaceAll","clear","remove","split",
            "zero","grow","load","stale","outside","outside_empty","restore","failed","loot","double"};
    static final StringBuilder log=new StringBuilder(
            "op,slot,mask,refs,stock,loot,skip,taken,rest,post_refs,post_mask,post_loot\n");
    int age;
    public Probe56() { NeoForge.EVENT_BUS.addListener(this::before); }
    static void check(boolean ok,String why) { if (!ok) throw new AssertionError(why); }

    static int index(BarrelBlockEntity b) {
        return b instanceof Proof56 p ? p.chronon$mask56() : -1;
    }

    static int scan(List<ItemStack> list,boolean refs) {
        int bits=0;
        for (int i=0;i<27;i++) {
            var s=list.get(i);
            if (!s.isEmpty()) check(s.getCount()==1 && s.is(Items.COBBLESTONE)
                    && s.getComponentsPatch().isEmpty(),"source item");
            if (refs?s!=ItemStack.EMPTY:!s.isEmpty()) bits|=1<<i;
        }
        return bits;
    }

    void run(ServerLevel w) {
        var pos=new BlockPos(8,5,8);
        check(w.setBlockAndUpdate(pos,Blocks.HOPPER.defaultBlockState())
            && w.setBlockAndUpdate(pos.above(),Blocks.BARREL.defaultBlockState())
            && w.setBlockAndUpdate(pos.east(),Blocks.REDSTONE_BLOCK.defaultBlockState()),"placement");
        var b=(BarrelBlockEntity)w.getBlockEntity(pos.above());
        var h=(HopperBlockEntity)w.getBlockEntity(pos);
        var a=(Access56)b;
        check(!h.getBlockState().getValue(HopperBlock.ENABLED),"lock");
        var lookup=w.registryAccess();
        var blank=b.saveWithoutMetadata(lookup);
        for (int k=0;k<27;k++) for (String op:CASES) {
            if (k!=0 || !op.equals("empty")) b.loadWithComponents(blank,lookup);
            h.clearContent();
            var list=a.chronon$get();
            check(scan(list,true)==0 && b.getLootTable()==null,"reset");
            var raw=new ItemStack(Items.COBBLESTONE);
            int other=(k+1)%27;
            switch(op) {
                case "empty" -> {}
                case "set" -> b.setItem(k,raw);
                case "iterator" -> { var it=list.listIterator(k); it.next(); it.set(raw); }
                case "sub" -> list.subList(k,k+1).set(0,raw);
                case "swap" -> { list.set(other,raw); Collections.swap(list,k,other); }
                case "replaceAll" -> list.subList(k,k+1).replaceAll(old -> raw);
                case "clear" -> { list.set(k,raw); b.clearContent(); }
                case "remove" -> { list.set(k,raw); check(b.removeItemNoUpdate(k)==raw,"remove"); }
                case "split" -> { raw.grow(1); list.set(k,raw); check(b.removeItem(k,1).getCount()==1,"split"); }
                case "zero","grow" -> {
                    raw.shrink(1);
                    list.set(k,raw);
                    if (op.equals("grow")) raw.grow(1);
                }
                case "load" -> {
                    list.set(k,raw);
                    var saved=b.saveWithoutMetadata(lookup);
                    list.clear();
                    b.loadWithComponents(saved,lookup);
                    check(a.chronon$get()!=list,"fresh list");
                }
                case "stale" -> { b.loadWithComponents(blank,lookup); list.set(k,raw); }
                case "outside","outside_empty","restore" -> {
                    var external=NonNullList.withSize(27,ItemStack.EMPTY);
                    a.chronon$set(external);
                    check(a.chronon$get()==external,"external alias");
                    if (!op.equals("outside_empty")) external.set(k,raw);
                    if (op.equals("restore")) a.chronon$set(list);
                }
                case "failed" -> {
                    list.set(k,raw);
                    try { list.set(k,null); throw new AssertionError("accepted null"); }
                    catch (NullPointerException expected) {}
                    try { list.set(k+32,ItemStack.EMPTY); throw new AssertionError("accepted offset"); }
                    catch (IndexOutOfBoundsException expected) {}
                }
                case "loot" -> b.setLootTable(BuiltInLootTables.EMPTY);
                case "double" -> { list.set(k,raw); list.set(other,new ItemStack(Items.COBBLESTONE)); }
                default -> throw new AssertionError(op);
            }
            var current=a.chronon$get();
            int mask=index(b),refs=scan(current,true),stock=scan(current,false),loot=b.getLootTable()==null?0:1;
            int count=Gate55.skips;
            Boolean result=VanillaInventoryCodeHooks.extractHook(w,h);
            check(result!=null && result==!h.isEmpty(),"hook");
            if (result) check(h.getItem(0).is(Items.COBBLESTONE) && h.getItem(0).getCount()==1
                             && h.getItem(0).getComponentsPatch().isEmpty(),"destination");
            for (int i=1;i<h.getContainerSize();i++) check(h.getItem(i).isEmpty(),"extra transfer");
            log.append(op);
            for (int n:new int[]{k,mask,refs,stock,loot,Gate55.skips-count,result?1:0,scan(a.chronon$get(),false),
                    scan(a.chronon$get(),true),index(b),b.getLootTable()==null?0:1}) log.append(',').append(n);
            log.append('\n');
        }
    }

    void before(ServerTickEvent.Pre e) {
        if (++age!=41) return;
        run(e.getServer().overworld());
        try { Files.writeString(Path.of("line.csv"),log); }
        catch (IOException ex) { throw new UncheckedIOException(ex); }
        System.out.println("LINE48_OK 1 3");
        e.getServer().halt(false);
    }
}
