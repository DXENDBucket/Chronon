package chronon.probe;

import chronon.live.Inline;
import java.util.function.*;
import java.lang.reflect.Method;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.Executor;

/** Only the worker opportunity schedule and the final consumer are controlled. */
public final class Order {
    static final class Pool implements Executor {
        final Deque<Runnable> mail=new ArrayDeque<>();
        boolean started;
        int turns;
        public void execute(Runnable r) {
            if(started)mail.add(r);
            else r.run(); // bootstrap the handle whose construction joins the answer
        }
        void step(){
            if(++turns>32)throw new AssertionError("never idle");
            mail.remove().run();
        }
        void drain(){while(!mail.isEmpty())step();}
    }
    static String trial(boolean same,int second,int gap) throws Exception {
        boolean direct=gap<0;
        Pool pool=new Pool();
        var ready=new ArrayDeque<Runnable>();
        var trace=new StringBuilder();
        // The signed server classes have no package. Use their public API across the package boundary.
        Class<?> handle=Class.forName("bpj"), factory=Class.forName("aqe");
        Object port=handle.getMethod("a",String.class,Consumer.class)
            .invoke(null,"ordered",(Consumer<Runnable>)ready::add);
        Method tell=handle.getMethod("a",Object.class);
        Method message=factory.getMethod("a",Runnable.class,long.class,IntSupplier.class);
        try(var sorter=(AutoCloseable)factory.getConstructor(List.class,Executor.class,int.class)
                .newInstance(List.of(port),direct?Inline.bind(pool):pool,Integer.MAX_VALUE)){
            Object send=factory.getMethod("a",handle,boolean.class).invoke(sorter,port,false);
            pool.started=true;
            tell.invoke(send,message.invoke(null,(Runnable)()->trace.append('A'),32L,(IntSupplier)()->20));
            for(int i=0;i<gap;i++)pool.step();
            int before=ready.size();
            tell.invoke(send,message.invoke(null,(Runnable)()->trace.append('B'),same?32L:64L,(IntSupplier)()->second));
            if(trace.length()!=0)throw new AssertionError("inline world work");
            pool.drain();
            int selected=ready.size();
            for(int i=0;i<2;i++){
                ready.remove().run();
                pool.drain();
            }
            String order=trace.toString();
            boolean first=direct || gap==2 || second>=20;
            if(!ready.isEmpty() || !pool.mail.isEmpty() || !Set.of("AB","BA").contains(order))
                throw new AssertionError("work");
            if((!same || second==20) && (order.charAt(0)=='A')!=first)
                throw new AssertionError("priority");
            return (same?1:0)+","+second+","+(direct?"caller":"worker")+","+gap+","+before+","+
                selected+","+order+","+order.charAt(0)+","+pool.turns;
        }
    }
    public static void main(String[] args) throws Exception {
        Class.forName("ab").getMethod("a").invoke(null);
        Class.forName("akt").getMethod("a").invoke(null);
        var rows=new ArrayList<String>();
        rows.add("same,rankB,executor,turns_before_B,selected_before_B,ready_before_run,order,winner,pool_turns");
        for(boolean same:new boolean[]{false,true})
            for(int rank:new int[]{10,20,30})
                for(int gap:new int[]{0,1,2,-1})rows.add(trial(same,rank,gap));
        Files.writeString(Path.of(args[0]),String.join("\n",rows)+"\n");
    }
}
