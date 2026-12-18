package chronon.live;

import com.mojang.brigadier.CommandDispatcher;
import java.lang.reflect.*;
import static chronon.live.Agent.names;

/** The only game-facing access used by the workshop, pinned to 1.21.1 mappings. */
final class Adapter {
    private final Thread owner=Thread.currentThread();
    private final Object server,level,storage,rate,stone,cobble,resource;
    private final Constructor<?> pos,stack,tagConstructor;
    private final Class<?> barrel,comparator;
    private final Method time,normal,loaded,power,entity,loot,at,item,num,empty,patch,plain,write;
    private final Method get,set,arrayIn,arrayOut,contains,permission,signal,text,say,players,queued;
    private final Method commands,dispatcher,getLong,putLong;

    final boolean fast=!Boolean.getBoolean("chronon.scan");
    private final Method vacant;
    long reads,shortcuts;
    record Port(Object in,Object center,Object out,Object signal) {}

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

    Adapter(Object server) throws ReflectiveOperationException {
        this.server=server;
        if (!(boolean)call(lookup("isSameThread"),server)) throw new IllegalStateException("server thread");
        level=call(lookup("overworld"),server);
        rate=call(lookup("tickRateManager"),server);
        storage=call(lookup("getCommandStorage"),server);
        commands=lookup("getCommands"); dispatcher=lookup("getDispatcher");
        permission=lookup("hasPermission",int.class);
        players=lookup("getPlayerCount"); queued=lookup("getPendingTasksCount");
        time=lookup("getGameTime"); normal=lookup("runsNormally");
        var p=type("BlockPos");
        pos=p.getConstructor(int.class,int.class,int.class);
        loaded=lookup("isLoaded",p); power=lookup("hasNeighborSignal",p); entity=lookup("getBlockEntity",p);
        barrel=type("BarrelBlockEntity"); comparator=type("ComparatorBlockEntity");
        signal=lookup("getOutputSignal"); loot=lookup("getLootTable");
        vacant=lookup("vacant");
        at=lookup("getItem",int.class); item=lookup("item"); num=lookup("getCount");
        empty=lookup("isEmpty"); patch=lookup("getComponentsPatch"); plain=lookup("plain");
        stack=type("ItemStack").getConstructor(type("ItemLike"),int.class);
        stone=type("Items").getField(names.getProperty("STONE")).get(null);
        cobble=type("Items").getField(names.getProperty("COBBLESTONE")).get(null);
        write=lookup("setItem",int.class,type("ItemStack"));
        tagConstructor=type("CompoundTag").getConstructor();
        resource=call(lookup("parse",String.class),null,"chronon:foundry");
        get=lookup("get",type("ResourceLocation"));
        set=lookup("set",type("ResourceLocation"),type("CompoundTag"));
        arrayIn=lookup("getIntArray",String.class); arrayOut=lookup("putIntArray",String.class,int[].class);
        contains=lookup("contains",String.class);
        getLong=lookup("getLong",String.class); putLong=lookup("putLong",String.class,long.class);
        text=lookup("literal",String.class); say=lookup("sendSystemMessage",type("Component"));
    }

    void check() {
        if (Thread.currentThread()!=owner) throw new IllegalStateException("wrong thread");
    }
    long time() { check(); return (long)call(time,level); }
    int players() { return (int)call(players,server); }
    int queued() { return (int)call(queued,server); }
    boolean running() { return (boolean)call(normal,rate); }
    boolean admin(Object source) { return (boolean)call(permission,source,4); }
    void reply(Object source,String s) { check(); call(say,source,call(text,null,s)); }
    @SuppressWarnings("unchecked")
    CommandDispatcher<Object> dispatcher() {
        return (CommandDispatcher<Object>)call(dispatcher,call(commands,server));
    }

    Ledger load(int ports) {
        Object tag=call(get,storage,resource);
        if (!(boolean)call(contains,tag,"ledger")) return new Ledger(ports,0,1);
        var b=Ledger.restore((int[])call(arrayIn,tag,"ledger"));
        Ledger.require(b.n==0 && b.ports==ports);
        return b;
    }
    void publish(Ledger b) {
        Object tag=make(tagConstructor);
        call(arrayOut,tag,"ledger",b.image());
        call(set,storage,resource,tag);
    }
    Port bind(int x,int y,int z) {
        return new Port(make(pos,x-1,y,z),make(pos,x,y,z),make(pos,x+1,y,z),make(pos,x+2,y,z));
    }
    private Object object(Object p) {
        return (boolean)call(loaded,level,p)?call(entity,level,p):null;
    }
    int signal(Port p) {
        var e=object(p.signal);
        return comparator.isInstance(e)?(int)call(signal,e):-1;
    }
    boolean hold(Port p) {
        return !(boolean)call(loaded,level,p.center) || (boolean)call(power,level,p.center);
    }
    private int count(Object box,int slot,Object expected) {
        reads++;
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
    // 1 accepted, 0 nothing to do, -1 cancelled, -2 unavailable, -3 blocked.
    int take(Port p,Ledger b,int id) {
        if (!b.accepts(id)) return -3;
        var box=object(p.in);
        if (!allowed(box)) return -2;
        if (fast && box.getClass()==barrel && (boolean)call(vacant,box)) {
            shortcuts++;
            return 0;
        }
        for(int i=0;i<27;i++) {
            int have=count(box,i,cobble);
            if (have<=0 || have>64) continue;
            change(p.in,box,i,cobble,have-1);
            b.take(id);
            return 1;
        }
        return 0;
    }
    int give(Port p,Ledger b,int id) {
        if (b.ready(id)==0) return 0;
        Object box=object(p.out);
        if (!allowed(box)) return -2;
        for(int i=0;i<27;i++) {
            int have=count(box,i,stone);
            if (have<0 || have>=64) continue;
            change(p.out,box,i,stone,have+1);
            b.give(id);
            return 1;
        }
        return -3;
    }

    // QA external write just before a wave. Never overwrite an unconsumed input.
    void insert(Port p,boolean foreign) {
        var box=object(p.in);
        Ledger.require(allowed(box) && count(box,26,cobble)==0);
        change(p.in,box,26,foreign?stone:cobble,1);
    }
    void checkStock(Port p,boolean foreign,int stones) {
        var left=object(p.in);
        var right=object(p.out);
        Ledger.require(allowed(left) && allowed(right));
        for(int k=0;k<27;k++) {
            Ledger.require(count(left,k,foreign?stone:cobble)==(foreign && k==26?1:0));
            Ledger.require(count(right,k,stone)==Math.clamp(stones-64*k,0,64));
        }
    }
}
