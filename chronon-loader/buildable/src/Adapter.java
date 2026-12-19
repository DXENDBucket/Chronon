package chronon.live;

import com.mojang.brigadier.CommandDispatcher;
import java.lang.reflect.*;
import static chronon.live.Agent.names;

/** The only game-facing access used by the workshop, pinned to 1.21.1 mappings. */
final class Adapter {
    private final Thread owner=Thread.currentThread();
    private final Object server,level,storage,resource,gold;
    private final Method blockState,block;
    private final Object[] raw=new Object[4],product=new Object[3];
    private final Constructor<?> pos,stack,tagConstructor;
    private final Class<?> barrel,comparator;
    private final Method time,loaded,power,entity,loot,at,item,num,empty,patch,plain,write;
    private final Method get,set,arrayIn,arrayOut,contains,signal,text,say,players;
    private final Method commands,dispatcher;

    final boolean fast=!Boolean.getBoolean("chronon.scan");
    private final Method vacant;
    record Port(Object in,Object center,Object out,Object signal,Object[] corners) {}

    private static Class<?> type(String id) throws ClassNotFoundException {
        return Class.forName(names.getProperty(id));
    }
    private static Method lookup(String id,Class<?>... args) throws ReflectiveOperationException {
        return type(names.getProperty(id+".owner")).getMethod(names.getProperty(id),args);
    }
    private static Object call(Method m,Object o,Object... args) {
        try { return m.invoke(o,args); }
        catch (ReflectiveOperationException e) { throw new IllegalStateException(m.toString(),e); }
    }
    private static Object make(Constructor<?> c,Object... args) {
        try { return c.newInstance(args); }
        catch (ReflectiveOperationException e) { throw new IllegalStateException(c.toString(),e); }
    }

    Adapter(Object server,Registry.Recipe[] recipes) throws ReflectiveOperationException {
        this.server=server;
        if (!(boolean)call(lookup("isSameThread"),server)) throw new IllegalStateException("server thread");
        level=call(lookup("overworld"),server);
        storage=call(lookup("getCommandStorage"),server);
        commands=lookup("getCommands"); dispatcher=lookup("getDispatcher");
        players=lookup("getPlayerCount");
        time=lookup("getGameTime");
        var p=type("BlockPos");
        pos=p.getConstructor(int.class,int.class,int.class);
        loaded=lookup("isLoaded",p); power=lookup("hasNeighborSignal",p); entity=lookup("getBlockEntity",p);
        blockState=lookup("getBlockState",p);
        block=lookup("getBlock");
        gold=type("Blocks").getField(names.getProperty("GOLD_BLOCK")).get(null);
        barrel=type("BarrelBlockEntity"); comparator=type("ComparatorBlockEntity");
        signal=lookup("getOutputSignal"); loot=lookup("getLootTable");
        vacant=lookup("vacant");
        at=lookup("getItem",int.class); item=lookup("item"); num=lookup("getCount");
        empty=lookup("isEmpty"); patch=lookup("getComponentsPatch"); plain=lookup("plain");
        stack=type("ItemStack").getConstructor(type("ItemLike"),int.class);
        var items=type("Items");
        for(int i=0;i<recipes.length;i++) {
            var r=recipes[i];
            raw[i+1]=items.getField(names.getProperty(r.raw())).get(null);
            product[i+1]=items.getField(names.getProperty(r.product())).get(null);
        }
        raw[3]=items.getField(names.getProperty("COAL")).get(null);
        write=lookup("setItem",int.class,type("ItemStack"));
        tagConstructor=type("CompoundTag").getConstructor();
        resource=call(lookup("parse",String.class),null,"chronon:buildable");
        get=lookup("get",type("ResourceLocation"));
        set=lookup("set",type("ResourceLocation"),type("CompoundTag"));
        arrayIn=lookup("getIntArray",String.class); arrayOut=lookup("putIntArray",String.class,int[].class);
        contains=lookup("contains",String.class);
        text=lookup("literal",String.class); say=lookup("sendSystemMessage",type("Component"));
    }

    void check() {
        if (Thread.currentThread()!=owner) throw new IllegalStateException("wrong thread");
    }
    long time() { check(); return (long)call(time,level); }
    int players() { return (int)call(players,server); }
    void reply(Object source,String s) { check(); call(say,source,call(text,null,s)); }
    @SuppressWarnings("unchecked")
    CommandDispatcher<Object> dispatcher() {
        return (CommandDispatcher<Object>)call(dispatcher,call(commands,server));
    }

    record Save(Ledger ledger,Layout layout) {}
    Save load(Registry.Cell[] cells) {
        Object tag=call(get,storage,resource);
        boolean hasLedger=(boolean)call(contains,tag,"ledger");
        boolean hasLayout=(boolean)call(contains,tag,"docks");
        Ledger.require(hasLedger==hasLayout);
        if(hasLedger) return new Save(Ledger.restore((int[])call(arrayIn,tag,"ledger")),
                                       Layout.restore((int[])call(arrayIn,tag,"docks")));
        var layout=new Layout();
        for(int i=0;i<cells.length;i++) {
            var c=cells[i];
            layout.attach(i,new Layout.Dock(c.x(),c.y(),c.z(),i));
        }
        return new Save(new Ledger(),layout);
    }
    void publish(Ledger b,Layout layout) {
        Object tag=make(tagConstructor);
        call(arrayOut,tag,"ledger",b.image());
        call(arrayOut,tag,"docks",layout.image());
        call(set,storage,resource,tag);
    }
    Port bind(Layout.Dock d) {
        int x=d.x(),y=d.y(),z=d.z();
        return new Port(make(pos,x-1,y,z),make(pos,x,y,z),make(pos,x+1,y,z),make(pos,x+2,y,z),
            new Object[]{make(pos,x-6,y,z-6),make(pos,x-6,y,z+6),make(pos,x+6,y,z-6),make(pos,x+6,y,z+6)});
    }
    // A 13x13 footprint intersects at most two chunk rows and two columns.
    // Check all corners before accessing any block or querying neighbor power.
    String state(Port p) {
        for(Object q:p.corners) if(!(boolean)call(loaded,level,q)) return "CHUNK";
        if(call(block,call(blockState,level,p.center))!=gold) return "CORE";
        if(!allowed(object(p.in)) || !allowed(object(p.out))) return "BARREL";
        return (boolean)call(power,level,p.center)?"POWER":"OPEN";
    }
    private Object object(Object p) {
        return (boolean)call(loaded,level,p)?call(entity,level,p):null;
    }
    int signal(Port p) {
        var e=object(p.signal);
        return comparator.isInstance(e)?(int)call(signal,e):-1;
    }
    private int count(Object box,int slot,Object expected) {
        Object s=call(at,box,slot);
        if ((boolean)call(empty,s)) return 0;
        if (call(item,s)!=expected || !(boolean)call(plain,call(patch,s))) return -1;
        return (int)call(num,s);
    }
    private boolean allowed(Object o) { return barrel.isInstance(o) && call(loot,o)==null; }


    // No inventory reference survives a transfer. Revalidate the exact slot before assigning credit.
    private void change(Object p,Object box,int slot,Object kind,int value) {
        call(write,box,slot,make(stack,kind,value));
        Ledger.require(object(p)==box && count(box,slot,kind)==value);
    }
    // 1 or 2 material, 3 coal, 0 empty, -1 cancelled, -2 unavailable, -3 blocked.
    int take(Port p,Ledger b,int id) {
        var box=object(p.in);
        if (!allowed(box)) return -2;
        if (fast && box.getClass()==barrel && (boolean)call(vacant,box)) return 0;
        int status=0;
        for(int i=0;i<27;i++) {
            Object stack=call(at,box,i);
            if ((boolean)call(empty,stack) || !(boolean)call(plain,call(patch,stack))) continue;
            Object itemType=call(item,stack);
            for(int kind=1;kind<=3;kind++) {
                if(itemType!=raw[kind]) continue;
                if(!b.accepts(id,kind)) { status=-3; break; }
                int n=(int)call(num,stack);
                if(n<1 || n>64) break;
                change(p.in,box,i,itemType,n-1);
                b.take(id,kind);
                return kind;
            }
        }
        return status;
    }
    int give(Port p,Ledger b,int id) {
        int kind=b.next(id);
        if (kind==0) return 0;
        Object box=object(p.out);
        if (!allowed(box)) return -2;
        for(int i=0;i<27;i++) {
            int have=count(box,i,product[kind]);
            if (have<0 || have>=64) continue;
            change(p.out,box,i,product[kind],have+1);
            b.give(id,kind);
            return kind;
        }
        return -3;
    }
}
