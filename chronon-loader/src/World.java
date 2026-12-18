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

    static void pause(Object server) {
        try {
            call(method("setFrozen",boolean.class),call(method("tickRateManager"),server),true);
        } catch (ReflectiveOperationException e) { throw new IllegalStateException(e); }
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

    // Used only in a synchronous block update. Neither external handlers nor retained aliases are allowed.
    private Method entries;
    private Object target,sample;
    private int projected;
    private final Object[] counts=new Object[65];

    Object project(Object original,Object box,int slot) {
        if (slot!=0 || box!=target) return original;
        main();
        projected++;
        return sample;
    }
    private void notifyNow(Object box,int group,int next) {
        if (target!=null) throw new IllegalStateException("nested notification");
        Object previous=counts[next];
        if (previous==null) previous=counts[next]=make(stack,stone,next);
        int before=count(box,stone);
        target=box;
        sample=previous;
        projected=0;
        try {
            // Same pair as setItem followed by the explicit mark. Only defer the backing list write.
            call(dirty,box);
            call(dirty,box);
        } finally { target=null; sample=null; }
        if (count(box,stone)!=before) throw new IllegalStateException("external mutation");
        System.out.println("SH overlay="+group+"/"+before+"/"+next+"/"+projected);
    }

    @SuppressWarnings("unchecked")
    private void commitList(Object box,int group,int n) {
        if (target!=null) throw new IllegalStateException("published during projection");
        var list=(java.util.List<Object>)call(entries,box);
        if (list.size()!=27) throw new IllegalStateException("shape");
        list.set(0,make(stack,stone,n));
        if (count(box,stone)!=n) throw new IllegalStateException("publication");
        System.out.println("SH write="+group+"/2/"+n);
    }

    private final Object[][] bound=new Object[2][];
    private final int[] saved=new int[2];
    private int lookups,loads,rechecks,reads;
    private boolean lending;

    public final class Inputs {
        private final Pair owner;
        private boolean live=true;
        private Inputs(Pair p) { owner=p; }
        public boolean valid() { main(); return live; }
        private void require(int slot) {
            if (!valid() || slot<0 || slot>=2) throw new IllegalStateException("not a live input");
        }
        public int get(int slot) {
            require(slot);
            return owner.physical(slot);
        }
        public void set(int slot,int n) {
            require(slot);
            if (n<0 || n>64) throw new IllegalArgumentException("quantity");
            Object b=owner.barrels[slot];
            call(write,b,0,make(stack,cobble,n));
            call(dirty,b);
            System.out.println("SH native="+owner.index+"/"+slot+"/"+n);
        }
    }

    public void borrow(int group,java.util.function.Consumer<Inputs> operation) {
        main();
        if (lending || pair==null || target!=null) throw new IllegalStateException("nested loan");
        Pair p=pair[group];
        if (p.inside) throw new IllegalStateException("nested callback");
        Inputs slots=new Inputs(p);
        lending=true;
        try { operation.accept(slots); }
        finally {
            slots.live=false;
            lending=false;
        }
        // The operation knows exactly two inputs. It cannot read or mutate the shared output.
        int a=p.physical(0),b=p.physical(1);
        rechecks+=2;
        if (a<0 || a>64 || b<0 || b>64 || a+b!=p.value(0)+p.value(1))
            throw new IllegalStateException("illegal transfer");
        System.out.println("SH refresh="+group+"/"+p.value(0)+"/"+p.value(1)+"/"+a+"/"+b);
        p.word=(p.word&0xffff0000)|a|(b<<8);
    }

    private long last;
    private int step=-1;
    private Pair[] pair;
    private Object comparator;
    private Method signal,analog;

    void setup() {
        try {
            signal=method("getOutputSignal");
            entries=barrel.getDeclaredMethod(names.getProperty("getItems"));
            entries.setAccessible(true);
            analog=method("getRedstoneSignalFromContainer",type("Container"));
        } catch (ReflectiveOperationException e) { throw new IllegalStateException(e); }
        command("chronon_arm",()->{
            if (step!=-1) throw new IllegalStateException("already armed");
            step=Math.toIntExact(read("chronon:shared"));
            last=time();
            System.out.println("SH arm="+step+" policy=C time="+last);
        });
    }

    boolean begin(long now) {
        if (step==-1 || last==now) return false;
        if (last+1!=now || pair!=null) throw new IllegalStateException("tick");
        last=now;
        step++;
        comparator=call(entity,level,make(position,9,4,4));
        lookups=loads=reads=rechecks=0;
        pair=new Pair[]{new Pair(0),new Pair(1)};
        Probe.active=this;
        System.out.println("SH tick="+step+" time="+now+" signal="+call(signal,comparator));
        return true;
    }

    void finish() {
        for (var p:pair) p.finish();
        System.out.println("SH acquire="+lookups+"/"+loads+"/"+rechecks+"/"+reads);
        Probe.active=null;
        System.out.println("SH packed="+step+"/"+saved[0]+"/"+saved[1]);
        pair=null;
        store("chronon:shared",step);
        System.out.println("SH done="+step+" signal="+call(signal,comparator));
    }

    void notice() {
        main();
        System.out.println("SH notice="+pair[0].physical(2)+" signal="+call(signal,comparator));
    }

    public Pair pair(int index) {
        main();
        if (pair==null || lending) throw new IllegalStateException("outside callback");
        return pair[index];
    }
    public int step() { main(); return step; }

    /** Fixed test layout. Slots 0/1 are the two inputs, 2 the shared receiver, 3 the drain. */
    public final class Pair {
        private final int index;
        private final Object[] barrels;
        private int word,published,writes;
        private java.util.function.Predicate<Pair> gate;
        private boolean inside;
        Pair(int index) {
            this.index=index;
            if (bound[index]!=null) {
                barrels=bound[index];
                word=saved[index];
                published=(word>>>16)&255;
                return;
            }
            barrels=new Object[4];
            for (int i=0;i<4;i++) {
                lookups++;
                barrels[i]=barrel(2+3*i,4,4+6*index);
                loads++;
                int n=physical(i);
                if (n<0 || n>64) throw new IllegalStateException("inventory");
                word|=n<<(8*i);
            }
            published=(word>>>16)&255;
        }
        private void check() {
            main();
            if (lending || pair==null || pair[index]!=this) throw new IllegalStateException("expired");
        }
        private int physical(int i) { reads++; return count(barrels[i],i<2?cobble:stone); }
        public int value(int i) {
            check();
            if (i<0 || i>3) throw new IndexOutOfBoundsException();
            return (word>>>(i*8))&255;
        }
        private void replace(int i,int n) {
            call(write,barrels[i],0,make(stack,i<2?cobble:stone,n));
            call(dirty,barrels[i]);
            if (physical(i)!=n) throw new IllegalStateException("commit");
            System.out.println("SH write="+index+"/"+i+"/"+n);
        }
        private void publish() {
            int n=value(2);
            if (n==published) return;
            commitList(barrels[2],index,n);
            published=n;
            writes++;
        }
        private void change(int i,int n) {
            if (n<0 || n>64) throw new IllegalStateException("count");
            word=(word&~(255<<(8*i))) | (n<<(8*i));
            if (i!=2) replace(i,n);
            else notifyNow(barrels[2],index,n);
        }
        public void watch(java.util.function.Predicate<Pair> listener) {
            check();
            if (inside) throw new IllegalStateException("reentry");
            gate=listener;
            System.out.println("SH watch="+index+"/"+(gate==null?0:1));
        }
        public int inspect() {
            check();
            publish();
            int n=physical(2);
            System.out.println("SH inspect="+index+"/"+n+"/"+call(analog,null,barrels[2]));
            return n;
        }
        public void drain() {
            int n=value(2),dest=value(3);
            if (dest+n>64 || n==0) throw new IllegalStateException("drain");
            change(2,0);
            change(3,dest+n);
            event("D");
        }
        public void press(int who) {
            check();
            if (inside || who<0 || who>1) throw new IllegalStateException("producer");
            if (gate!=null) {
                inside=true;
                boolean cancel;
                try { cancel=gate.test(this); }
                finally { inside=false; }
                if (cancel) { event("X"+who); return; }
            }
            if (value(who)==0 || value(2)>=64) { event("F"+who); return; }
            change(who,value(who)-1);
            change(2,value(2)+1);
            event("P"+who);
        }
        private void event(String op) {
            System.out.println("SH op="+index+"/"+op+"/"+value(0)+"/"+value(1)+"/"+value(2)+"/"+value(3));
        }
        private void finish() {
            publish();
            for (int i=0;i<4;i++) if (value(i)!=physical(i)) throw new IllegalStateException("stale slot");
            bound[index]=barrels;
            saved[index]=word;
            event("E"+writes);
        }
    }

}
