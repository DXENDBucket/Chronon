package chronon.host;

import com.mojang.brigadier.CommandDispatcher;
import com.mojang.brigadier.builder.LiteralArgumentBuilder;
import java.lang.reflect.*;
import static chronon.host.Agent.names;

/** Tiny adapter scoped to loaded vanilla barrels in the isolated fixture. */
public final class World {
    private final Object server,level,storage,rate,stone,cobble;
    private final Thread owner=Thread.currentThread();
    private final Constructor<?> position,stack;
    private final Class<?> barrel;
    private final Method time,running,loaded,power,entity,at,item,num,empty,patch,plain,write,dirty;
    private final Method key,get,set,longIn,longOut,copy,permission;
    private final CommandDispatcher<Object> dispatcher;

    private static Class<?> type(String alias) throws ReflectiveOperationException {
        return Class.forName(names.getProperty(alias));
    }

    private static Method method(String name,Class<?>... args) throws ReflectiveOperationException {
        return type(names.getProperty(name+".owner")).getMethod(names.getProperty(name),args);
    }

    private static Object call(Method method,Object target,Object... args) {
        try { return method.invoke(target,args); }
        catch (ReflectiveOperationException e) { throw new IllegalStateException(method.toString(),e); }
    }

    private static Object make(Constructor<?> constructor,Object... args) {
        try { return constructor.newInstance(args); }
        catch (ReflectiveOperationException e) { throw new IllegalStateException(e); }
    }

    @SuppressWarnings("unchecked")
    World(Object server) {
        this.server=server;
        try {
            if (!(boolean)call(method("isSameThread"),server)) throw new IllegalStateException("thread");
            level=call(method("overworld"),server);
            storage=call(method("getCommandStorage"),server);
            rate=call(method("tickRateManager"),server);
            dispatcher=(CommandDispatcher<Object>)call(method("getDispatcher"),call(method("getCommands"),server));
            permission=method("hasPermission",int.class);
            time=method("getGameTime");
            running=method("runsNormally");
            var pos=type("BlockPos");
            position=pos.getConstructor(int.class,int.class,int.class);
            loaded=method("isLoaded",pos);
            power=method("hasNeighborSignal",pos);
            entity=method("getBlockEntity",pos);
            barrel=type("BarrelBlockEntity");
            at=method("getItem",int.class);
            item=method("item");
            num=method("getCount");
            empty=method("isEmpty");
            patch=method("getComponentsPatch");
            plain=method("plain");
            stack=type("ItemStack").getConstructor(type("ItemLike"),int.class);
            stone=type("Items").getField(names.getProperty("STONE")).get(null);
            cobble=type("Items").getField(names.getProperty("COBBLESTONE")).get(null);
            write=method("setItem",int.class,type("ItemStack"));
            dirty=method("setChanged");
            key=method("parse",String.class);
            get=method("get",type("ResourceLocation"));
            set=method("set",type("ResourceLocation"),type("CompoundTag"));
            longIn=method("getLong",String.class);
            longOut=method("putLong",String.class,long.class);
            copy=method("copy");
        } catch (ReflectiveOperationException e) { throw new IllegalStateException(e); }
    }

    private void main() {
        if (Thread.currentThread()!=owner) throw new IllegalStateException("wrong thread");
    }

    boolean running() { main(); return (boolean)call(running,rate); }
    public long time() { main(); return (long)call(time,level); }

    public void command(String name,Runnable action) {
        main();
        if (dispatcher.getRoot().getChild(name)!=null) throw new IllegalArgumentException(name);
        dispatcher.register(LiteralArgumentBuilder.<Object>literal(name)
            .requires(source->(boolean)call(permission,source,4))
            .executes(context->{ main(); action.run(); return 1; }));
    }

    public long read(String id) {
        main();
        return (long)call(longIn,call(get,storage,call(key,null,id)),"phase");
    }

    public void store(String id,long value) {
        main();
        Object k=call(key,null,id);
        Object tag=call(copy,call(get,storage,k));
        call(longOut,tag,"phase",value);
        call(set,storage,k,tag);
    }

    public boolean powered(int x,int y,int z) {
        main();
        Object p=make(position,x,y,z);
        return (boolean)call(loaded,level,p) && (boolean)call(power,level,p);
    }

    private Object barrel(int x,int y,int z) {
        Object p=make(position,x,y,z);
        if (!(boolean)call(loaded,level,p)) return null;
        Object b=call(entity,level,p);
        return barrel.isInstance(b)?b:null;
    }

    private int count(Object b,Object expected) {
        if (b==null) return -1;
        Object v=call(at,b,0);
        if ((boolean)call(empty,v)) return 0;
        if (call(item,v)!=expected || !(boolean)call(plain,call(patch,v))) return -1;
        return (int)call(num,v);
    }

    public int input(int x,int y,int z) { main(); return count(barrel(x,y,z),cobble); }
    public int output(int x,int y,int z) { main(); return count(barrel(x,y,z),stone); }

    /** One slot, no loot, no callbacks, main thread only. Never retry a partially failed commit. */
    public boolean press(int x,int y,int z) {
        main();
        Object in=barrel(x,y,z),out=barrel(x,y-1,z);
        int a=count(in,cobble),b=count(out,stone);
        if (a<=0 || a>64 || b<0 || b>=64 || !powered(x,y,z)) return false;
        Object take=make(stack,cobble,a-1),give=make(stack,stone,b+1);
        call(write,in,0,take);
        call(write,out,0,give);
        call(dirty,in);
        call(dirty,out);
        return true;
    }
}
