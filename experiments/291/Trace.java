package chronon.live;

import java.nio.file.*;
import java.util.*;
import java.util.concurrent.*;
import java.io.*;
import static chronon.live.Cases.*;

public final class Trace {
    static final Pos A=new Pos(32,0);
    static Object data(int id,int bytes){
        Object t=tag();
        call(t,"a",new Class[]{String.class,int.class},"id",id);
        call(t,"a",new Class[]{String.class,byte[].class},"payload",new byte[bytes]);
        return t;
    }
    static int id(Object t){
        return t==null?-1:(int)call(t,"h",new Class[]{String.class},"id");
    }
    static Object get(Worker w,Pos p){
        var f=(CompletableFuture<?>)call(w.handle,"a",new Class[]{cls("dcd")},p.pos());
        return ((Optional<?>)f.orTimeout(12,TimeUnit.SECONDS).join()).orElse(null);
    }
    static Object storage(Worker w)throws Exception{
        var f=cls("dwl").getDeclaredField("d");
        f.setAccessible(true);return f.get(w.handle);
    }
    static void probe(PrintWriter out,String key,Worker w,int expected)throws Exception{
        Object tag=get(w,A);
        Object store=storage(w),pos=A.pos();
        var state=Retain.store(store,pos);
        int actual=id(state.read.invoke(store,pos));
        if(actual!=expected || (id(tag)!=expected && !key.equals("foreign")))throw new AssertionError(key);
        out.println(key+","+id(tag)+","+actual+","+state.held+","+state.map.size());
    }
    public static void main(String[] args)throws Throwable{
        Path folder=Path.of("region");
        try(var out=new PrintWriter("result.csv","UTF-8")){
            out.println("name,reply,disk,held,entries");
            try(var w=new Worker(folder);var other=new Worker(Path.of("other"))){
                probe(out,"empty",w,-1);
                var input=data(1,16);
                w.put(A,input);
                probe(out,"initial",w,1);
                var stale=get(w,A);
                call(input,"a",new Class[]{String.class,int.class},"id",44);
                call(stale,"a",new Class[]{String.class,int.class},"id",55);
                ((byte[])call(stale,"m",new Class[]{String.class},"payload"))[0]=1;
                if(((byte[])call(get(w,A),"m",new Class[]{String.class},"payload"))[0]!=0)
                    throw new AssertionError("alias");
                probe(out,"mutated",w,1);
                other.put(A,data(22,10));
                probe(out,"other",other,22);
                probe(out,"original",w,1);
                w.put(A,null);probe(out,"delete",w,-1);
                w.put(A,data(2,16));
                Retain.fail=true;
                try{w.put(A,data(3,16));throw new AssertionError("expected failure");}
                catch(CompletionException ex){if(!(ex.getCause() instanceof IOException))throw ex;}
                probe(out,"failed",w,2);
                var owner=storage(w);
                if(!Retain.mode.equals("off")){
                    Retain.after=()->{
                        try{Retain.put(owner,A.pos(),data(5,16));}
                        catch(Throwable ex){throw new AssertionError(ex);}
                    };
                }
                w.put(A,data(4,16));
                if(Retain.mode.equals("off"))w.put(A,data(5,16));
                probe(out,"reentrant",w,5);
                w.put(A,data(6,65536));probe(out,"oversize",w,6);
                w.put(A,data(7,3000));w.put(new Pos(33,0),data(8,3000));
                probe(out,"evicted",w,7);
                w.put(A,data(9,16));w.flush();
                // Another writer with direct access to the open file, outside the owner contract.
                Retain.store(owner,A.pos()).write.invoke(owner,A.pos(),data(10,16));
                probe(out,"foreign",w,10);
                Retain.store(owner,A.pos()).clear();
                probe(out,"invalidated",w,10);
            }
            if(!Retain.stores.isEmpty())throw new AssertionError("surviving store");
            try(var w=new Worker(folder)){
                probe(out,"reopened",w,10);
                w.put(A,data(11,16));probe(out,"replacement",w,11);
            }
            if(!Retain.stores.isEmpty())throw new AssertionError("close");
        }
        System.out.println("RETAIN "+Retain.mode);
    }
}
