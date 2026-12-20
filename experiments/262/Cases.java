package chronon.live;

import java.lang.reflect.*;
import java.nio.file.*;
import java.util.concurrent.*;
import java.io.*;

public final class Cases {
    static Class<?> cls(String name){
        try{return Class.forName(name);}catch(Exception e){throw new IllegalStateException(e);}
    }
    static Object construct(String name,Class<?>[] types,Object... args){
        try{var c=cls(name).getDeclaredConstructor(types);c.setAccessible(true);return c.newInstance(args);}
        catch(Exception e){throw new IllegalStateException(e);}
    }
    static Object call(Object o,String method,Class<?>[] types,Object... args){
        try{return o.getClass().getMethod(method,types).invoke(o,args);}
        catch(Exception e){throw new IllegalStateException(e);}
    }
    record Pos(int e,int f) {
        Object pos(){return construct("dcd",new Class[]{int.class,int.class},e,f);}
    }
    static final Pos LAST=new Pos(31,31), ZERO=new Pos(0,0);
    static final class Worker implements AutoCloseable {
        final Object handle;
        Worker(Path path){
            Object info=construct("dws",new Class[]{String.class,cls("akq"),String.class},"region-scans",null,"chunk");
            handle=construct("dwl",new Class[]{cls("dws"),Path.class,boolean.class},info,path,true);
        }
        @SuppressWarnings("unchecked")
        CompletableFuture<Void> a(Pos p,Object tag){
            return (CompletableFuture<Void>)call(handle,"a",new Class[]{cls("dcd"),cls("ub")},p.pos(),tag);
        }
        void put(Pos p,Object tag){a(p,tag).orTimeout(12,TimeUnit.SECONDS).join();}
        boolean get(Pos p,int radius){return (boolean)call(handle,"a",new Class[]{cls("dcd"),int.class},p.pos(),radius);}
        void flush(){((CompletableFuture<?>)call(handle,"a",new Class[]{boolean.class},true)).join();}
        public void close()throws Exception{((AutoCloseable)handle).close();}
    }
    static Object tag(){return construct("ub",new Class[0]);}
    static Object data(String kind) {
        if(kind.equals("delete"))return null;
        var t=tag();
        if(!kind.equals("missing"))call(t,"a",new Class[]{String.class,int.class},"DataVersion",
            switch(kind){case "old" -> 3440;case "boundary" -> 3441;default -> 3955;});
        if(kind.equals("blend"))call(t,"a",new Class[]{String.class,cls("uy")},"blending_data",tag());
        if(kind.equals("wrong"))call(t,"a",new Class[]{String.class,String.class},"blending_data","not a compound");
        return t;
    }
    static final StringBuilder log=new StringBuilder("case,site,x,z,radius,result\n");
    static void probe(Worker w,String scenario,String label,Pos pos,int r){
        boolean old=w.get(pos,r);
        log.append(scenario+","+label+","+pos.e+","+pos.f+","+r+","+(old?1:0)+"\n");
    }
    static void await(CountDownLatch gate){
        try{if(!gate.await(10,TimeUnit.SECONDS))throw new IllegalStateException("mailbox timeout");}
        catch(InterruptedException e){throw new IllegalStateException(e);}
    }
    static void stable(String kind)throws Exception{
        Path dir=Path.of(kind);
        try(var w=new Worker(dir)) {
            if(!kind.equals("empty"))w.put(LAST,data(kind));
            probe(w,kind,"outside",ZERO,30);
            probe(w,kind,"edge",ZERO,31);
            probe(w,kind,"point",LAST,0);
            probe(w,kind,"again",LAST,0);
        }
        try(var w=new Worker(dir)){probe(w,kind,"cold",LAST,0);}
    }
    static void pending(String kind)throws Exception{
        Path dir=Path.of(kind);
        try(var w=new Worker(dir)){
            if(kind.equals("remove")||kind.equals("overwrite"))w.put(LAST,data("old"));
            var edited=new CountDownLatch(1);var sent=new CountDownLatch(1);
            Blank.afterEdit=()->{edited.countDown();await(sent);};
            Blank.enqueued=sent::countDown;
            CompletableFuture<Void> f=w.a(LAST,data(switch(kind){
                case "remove" -> "delete";case "overwrite" -> "current";default -> "old";}));
            await(edited);
            if(kind.equals("cancel") && !f.cancel(false))throw new IllegalStateException("cancel");
            probe(w,kind,"inflight",LAST,0);
            Blank.afterEdit=Blank.enqueued=null;
            if(!f.isCancelled())f.join();
            w.flush();
        }
        try(var w=new Worker(dir)){probe(w,kind,"cold",LAST,0);}
    }
    static void inject(String kind)throws Exception{
        Path dir=Path.of(kind);
        try(var w=new Worker(dir)){
            Runnable change=()->w.put(LAST,data("old"));
            if(kind.equals("between"))Blank.beforeDecision=change;
            else Blank.afterDecision=change;
            probe(w,kind,"during",LAST,0);
            Blank.beforeDecision=Blank.afterDecision=null;
            probe(w,kind,"cached",LAST,0);
        }
        try(var w=new Worker(dir)){probe(w,kind,"cold",LAST,0);}
    }
    public static void main(String[] args)throws Exception{
        for(String k:new String[]{"empty","current","old","boundary","missing","blend","wrong"})stable(k);
        try(var w=new Worker(Path.of("corners"))){
            w.put(new Pos(-1,-1),data("blend"));
            w.put(new Pos(32,32),data("old"));
            probe(w,"corners","negative",ZERO,1);
            probe(w,"corners","positive",LAST,1);
            probe(w,"corners","gap",new Pos(15,15),15);
        }
        if(!Blank.mode.equals("B")){
            for(String k:new String[]{"pending","remove","overwrite","cancel"})pending(k);
            try(var w=new Worker(Path.of("failure"))){
                w.put(LAST,data("old"));Blank.failOnce=true;
                probe(w,"failure","first",LAST,0);
                if(Blank.failOnce)throw new IllegalStateException("missing fault");
            }
            inject("between");inject("late");
        }
        Files.writeString(Path.of("cases.csv"),log);
        System.out.println("CASES "+Blank.mode);
        System.exit(0); // All disposable workers closed. Do not wait for the host executor idle timeout.
    }
}
