package chronon.live;

import it.unimi.dsi.fastutil.longs.Long2ObjectLinkedOpenHashMap;
import java.lang.instrument.Instrumentation;
import java.util.*;
import java.util.concurrent.*;

/** Link the actual patched classes without bootstrapping Minecraft. Then compare
 * the selector with direct traversal of the same holder identities and futures. */
public final class Check223 {
    private static final Object missing=new Object();
    private static final CompletableFuture<Object> unloaded=CompletableFuture.completedFuture(missing);
    private static int cases,queried,skipped;
    private static final String mode=System.getProperty("subset223");
    private static final boolean array=mode.equals("array") || mode.equals("verify");
    private static final boolean verify=mode.equals("verify");

    public static void premain(String arg,Instrumentation inst) { Subset223.premain(inst); }
    private static void check(boolean ok) { if(!ok) throw new AssertionError("case "+cases); }

    private static final class Holder implements Subset223.Holder {
        volatile CompletableFuture<Object> future;
        Holder(CompletableFuture<Object> value) { future=value; }
        public CompletableFuture<Object> a() { return future; }
        void change(CompletableFuture<Object> value) { future=value; Subset223.changed(); }
    }

    private record Result(List<Holder> calls,List<Object> before,List<Object> after,int next,Throwable error) {}
    private static Result consume(Iterator<?> it,int seed,boolean record) {
        var calls=new ArrayList<Holder>();
        var out=new ArrayList<>();
        Throwable error=null;
        while(it.hasNext()) {
            Holder holder=(Holder)it.next();
            CompletableFuture<Object> future=holder.a();
            if(future!=unloaded) calls.add(holder);
            try {
                Object value=future.getNow(missing);
                Object chunk=value==missing?null:value;
                if(record) {
                    Subset223.result(chunk);
                    queried++;
                }
                if(chunk!=null) out.add(chunk);
            } catch(CompletionException | CancellationException ex) {
                error=ex.getCause()==null?ex:ex.getCause();
                break;
            }
        }
        var before=List.copyOf(out);
        var random=new Random(seed);
        Collections.shuffle(out,random);
        return new Result(calls,before,out,random.nextInt(),error);
    }
    private static final class Level {
        final Long2ObjectLinkedOpenHashMap<Holder> map=new Long2ObjectLinkedOpenHashMap<>();
        Subset223.View cached;
        Iterator<?> next() {
            var source=map.values();
            cached=Subset223.select(source,cached);
            return cached.iterator();
        }
        void compare(int seed) {
            var reference=consume(map.values().iterator(),seed,false);
            Subset223.visible(map.size());
            int start=queried;
            var test=consume(next(),seed,true);
            check(reference.equals(test));
            skipped+=map.size()-(queried-start);
            cases++;
        }
    }

    private static void matrix() {
        for(int n:new int[]{0,1,2,7,16,127,1521,2201}) for(int seed=0;seed<12;seed++) {
            Random random=new Random(seed);
            Level first=new Level(),second=new Level();
            Holder remote=new Holder(unloaded);
            second.map.put(0,remote);
            for(int i=0;i<n;i++) first.map.put(i,new Holder(switch(random.nextInt(10)) {
                case 0 -> new CompletableFuture<>();
                case 1 -> CompletableFuture.completedFuture(new Object());
                case 2 -> CompletableFuture.completedFuture(missing);
                default -> unloaded;
            }));
            first.compare(seed);
            var initial=first.cached;
            for(var h:first.map.values()) if(!h.a().isDone()) h.a().complete(new Object());
            first.compare(seed);
            check(first.cached==initial); // Future completion is not an assignment.
            second.compare(seed);
            remote.change(new CompletableFuture<>());
            first.compare(seed);
            check(first.cached!=initial);
            second.compare(seed);
            if(n>0) {
                first.map.get(0).change(CompletableFuture.completedFuture(new Object()));
                first.compare(seed);
                first.map.get(0).change(unloaded);
                first.compare(seed);
            }
            Level next=new Level();
            for(int i=n-1;i>=0;i--) next.map.put(i,first.map.get(i));
            next.cached=first.cached; // Even a missed clear must fail the view-identity test.
            next.compare(seed);
            check(next.cached!=first.cached);
        }
    }

    private static void transition(int kind) {
        Level level=new Level();
        Holder active=new Holder(CompletableFuture.completedFuture(new Object()));
        Holder absent=new Holder(unloaded);
        Holder later=new Holder(new CompletableFuture<>());
        level.map.put(1,absent);
        level.map.put(2,active);
        level.map.put(3,absent);
        level.map.put(4,later);
        Subset223.visible(4);
        var it=level.next();
        check(it.hasNext() && it.next()==active);
        Subset223.result(active.a().getNow(null));
        check(it.hasNext());
        if(kind==0) absent.change(CompletableFuture.completedFuture(new Object()));
        if(kind==1) unloaded.obtrudeValue(new Object());
        if(kind==2) later.change(unloaded);
        if(kind==3) {
            new Level().compare(11);
            Subset223.changed();
        }
        check(it.next()==absent);
        Subset223.result(absent.a().getNow(missing)==missing?null:absent);
        check(it.next()==later);
        later.a().complete(new Object());
        Subset223.result(later.a().getNow(missing)==missing?null:later);
        check(!it.hasNext());
        unloaded.obtrudeValue(missing);
        cases++;
    }

    private static void abnormal() throws InterruptedException {
        Level level=new Level();
        var first=new Holder(CompletableFuture.completedFuture(new Object()));
        var empty=new Holder(unloaded);
        level.map.put(1,first);
        level.map.put(2,empty);
        level.map.put(3,new Holder(CompletableFuture.completedFuture(new Object())));
        for(Throwable problem:new Throwable[]{new IllegalArgumentException(),new CancellationException()}) {
            unloaded.obtrudeException(problem);
            var expected=consume(level.map.values().iterator(),4,false);
            check(expected.error()==problem && expected.before().size()==1);
            check(consume(level.next(),4,false).equals(expected));
            unloaded.obtrudeValue(missing);
            var failed=new CompletableFuture<Object>();
            failed.completeExceptionally(problem);
            first.change(failed);
            expected=consume(level.map.values().iterator(),4,false);
            check(expected.error()==problem && expected.before().isEmpty());
            check(consume(level.next(),4,false).equals(expected));
            first.change(CompletableFuture.completedFuture(new Object()));
        }
        if(verify) {
            var stale=level.next();
            check(stale.next()==first);
            empty.future=CompletableFuture.completedFuture(new Object()); // Unsupported missing hook.
            try {
                stale.next();
                throw new AssertionError("missed promotion");
            } catch(IllegalStateException expected) {
                check(expected.getMessage().contains("mismatch at 1"));
            }
        }
        var other=new Thread(()->empty.change(unloaded));
        other.start();
        other.join();
        var raw=level.next();
        check(raw.next()==first && raw.next()==empty);
    }

    public static void main(String[] args) throws Exception {
        for(String name:new String[]{"apz","aqb","aqs"}) {
            Class<?> cls=Class.forName(name,false,Check223.class.getClassLoader());
            cls.getDeclaredMethods();
            if(name.equals("apz")) check(Subset223.Holder.class.isAssignableFrom(cls)==array);
            if(name.equals("aqb") && array) cls.getDeclaredField("chronon$subset223");
        }
        if(!array) return;
        Subset223.register(unloaded,missing);
        Subset223.step(0,1);
        matrix();
        for(int i=0;i<4;i++) transition(i);
        Subset223.step(1,1);
        abnormal();
        System.out.println("CHECK223 "+mode+" cases="+cases+" matrixQueries="+queried+
                " matrixSkipped="+skipped+" mutant="+verify);
    }
}
