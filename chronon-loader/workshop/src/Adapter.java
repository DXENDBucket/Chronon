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
        at=lookup("getItem",int.class); item=lookup("item"); num=lookup("getCount");
        empty=lookup("isEmpty"); patch=lookup("getComponentsPatch"); plain=lookup("plain");
        stack=type("ItemStack").getConstructor(type("ItemLike"),int.class);
        stone=type("Items").getField(names.getProperty("STONE")).get(null);
        cobble=type("Items").getField(names.getProperty("COBBLESTONE")).get(null);
        write=lookup("setItem",int.class,type("ItemStack"));
        tagConstructor=type("CompoundTag").getConstructor();
        resource=call(lookup("parse",String.class),null,"chronon:workshop");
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

    Batch saved(boolean scan) {
        check();
        Object tag=call(get,storage,resource);
        if (!(boolean)call(contains,tag,"head")) {
            if ((boolean)call(contains,tag,"other") || (boolean)call(contains,tag,"retired"))
                throw new IllegalStateException("incomplete workshop state");
            return null;
        }
        return Batch.restore(new Batch.Image((int[])call(arrayIn,tag,"head"),
                (int[])call(arrayIn,tag,"other"),(int[])call(arrayIn,tag,"mask")),scan);
    }
    long retired() {
        long value=(long)call(getLong,call(get,storage,resource),"retired");
        if (value<0) throw new IllegalStateException("negative retirement");
        return value;
    }
    void save(Batch.Image image,long retired) {
        check();
        // Dedicated namespaced root. Old arrays are never modified after publication.
        Object next=make(tagConstructor);
        call(arrayOut,next,"head",image.head());
        call(arrayOut,next,"other",image.other());
        call(arrayOut,next,"mask",image.mask());
        call(putLong,next,"retired",retired);
        call(set,storage,resource,next);
    }
    private Object object(int x,int y,int z) {
        var p=make(pos,x,y,z);
        return (boolean)call(loaded,level,p)?call(entity,level,p):null;
    }
    int signal(Registry.Cell c) {
        var e=object(c.x()+(c.z()==7?1:2),c.y(),c.z());
        return comparator.isInstance(e)?(int)call(signal,e):-1;
    }
    boolean hold(Registry.Cell c) {
        var p=make(pos,c.x(),c.y(),c.z());
        return !(boolean)call(loaded,level,p) || (boolean)call(power,level,p);
    }
    private int count(Object box,int slot,Object expected) {
        Object s=call(at,box,slot);
        if ((boolean)call(empty,s)) return 0;
        if (call(item,s)!=expected || !(boolean)call(plain,call(patch,s))) return -1;
        return (int)call(num,s);
    }
    private boolean allowed(Object o) { return barrel.isInstance(o) && call(loot,o)==null; }

    // No mutable ItemStack escapes. Native credit only crosses this boundary once.
    int offer(Registry.Cell c,Batch batch,boolean veto) {
        check();
        if (veto) return -1;
        var b=object(c.x(),c.y(),c.z());
        if (!allowed(b)) return -2;
        for(int i=0;i<27;i++) {
            int have=count(b,i,stone);
            if (have<0 || have>=64) continue;
            var item=make(stack,stone,have+1);
            call(write,b,i,item);
            if (object(c.x(),c.y(),c.z())!=b || count(b,i,stone)!=have+1)
                throw new IllegalStateException("reentrant outlet, do not retry");
            batch.sentOne();
            return 1;
        }
        return -3;
    }

    /** Only plain items. Never manufacture a loot roll, keep aliases, or write a stale container. */
    int press(Registry.Cell c,int index,long gameTime,boolean veto,Module.Observer observer) {
        check();
        Object a=object(c.x()-1,c.y(),c.z()),b=object(c.x()+1,c.y(),c.z());
        if (!allowed(a) || !allowed(b) || a==b) return 0;
        int i=0,j=0,in=0,out=0;
        while(i<27 && (in=count(a,i,cobble))<=0) i++;
        if (i==27 || in>64) return 0;
        while(j<27) {
            out=count(b,j,stone);
            if (out>=0 && out<64) break;
            j++;
        }
        if (j==27) return 0;
        if (!veto) {
            Object left=make(stack,cobble,in-1),right=make(stack,stone,out+1);
            // Vanilla setItem performs setChanged and the associated comparator notification.
            call(write,a,i,left);
            if (count(a,i,cobble)!=in-1 || count(b,j,stone)!=out)
                throw new IllegalStateException("reentrant change during transfer");
            call(write,b,j,right);
        }
        int result=count(b,j,stone);
        if (count(a,i,cobble)!=in-(veto?0:1) || result!=out+(veto?0:1))
            throw new IllegalStateException("incomplete press");
        observer.after(index,gameTime,out,result,veto);
        return veto?-1:1;
    }
}
