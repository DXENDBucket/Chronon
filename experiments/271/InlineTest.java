package chronon.live;

import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public final class InlineTest {
    static void check(boolean pass){if(!pass)throw new AssertionError();}
    public static void main(String[] args) throws Exception {
        var fall=new ArrayDeque<Runnable>();
        var scheduler=new Inline(fall::add);
        // Models the original post-release self-submission. No stack growth or re-entry.
        var rounds=new Runnable(){
            int n;
            boolean busy;
            public void run(){
                check(!busy);busy=true;
                if(++n<100000)scheduler.execute(this);
                busy=false;
            }
        };
        scheduler.execute(rounds);
        check(rounds.n==100000 && fall.isEmpty());
        var broken=new Runnable(){
            int n;
            public void run(){
                if(++n==1) {
                    scheduler.execute(this);
                    throw new RejectedExecutionException("inside the job");
                }
            }
        };
        try{scheduler.execute(broken);throw new AssertionError();}
        catch(IllegalStateException expected){check(expected.getCause() instanceof RejectedExecutionException);}
        check(fall.size()==1 && broken.n==1);fall.remove().run();check(broken.n==2);
        try{scheduler.execute(Inline::outside);throw new AssertionError();}
        catch(IllegalStateException expected){check(expected.getCause() instanceof IllegalStateException);}
        Inline.outside();
        // A racing producer may legitimately acquire ownership between release and resubmission.
        var held=new AtomicBoolean();
        var queue=new ConcurrentLinkedQueue<Integer>();
        var counts=new AtomicIntegerArray(40000);
        var executing=new AtomicInteger();
        var box=new Runnable(){
            void wake(){if(!queue.isEmpty() && held.compareAndSet(false,true))scheduler.execute(this);}
            public void run(){
                check(executing.incrementAndGet()==1);
                Integer key=queue.poll();
                if(key!=null)check(counts.incrementAndGet(key)==1);
                check(executing.decrementAndGet()==0);
                held.set(false);
                wake();
            }
        };
        var futures=new ArrayList<Future<?>>();
        try(var pool=Executors.newFixedThreadPool(4)){
            for(int j=0;j<4;j++){
                int first=j*10000;
                futures.add(pool.submit(()->{for(int i=first;i<first+10000;i++){queue.add(i);box.wake();}}));
            }
            for(var future:futures)future.get();
        }
        for(int i=0;i<counts.length();i++)check(counts.get(i)==1);
        check(fall.isEmpty() && queue.isEmpty() && !held.get());
        System.out.println("100000 turns, 40000 concurrent inputs, rejection and reentry checked");
    }
}
