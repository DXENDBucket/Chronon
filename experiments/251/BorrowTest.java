package chronon.live;

import java.util.ArrayList;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.RejectedExecutionException;

/** Same methods as the agent. The harness supplies the single consumer acquired by vanilla CAS. */
public class BorrowTest {
    static void expect(boolean yes) { if(!yes)throw new AssertionError(); }
    static Object other=new Object(), item=new Object(), target=new Object();
    static int masks;
    static void reset(Runnable task) {
        Handoff.owner=Thread.currentThread();
        Handoff.wanted=new Handoff.Request(target);
        Handoff.loop=target;
        Handoff.normal=System.nanoTime()-1;
        Handoff.extra=Handoff.normal+1_000_000_000;
        Handoff.outer=true;
        Borrow.open(task,item,target);
    }
    static void lanes(int mask,int arrival) {
        var queues=new ArrayList<ConcurrentLinkedQueue<Object>>();
        for(int i=0;i<4;i++) {
            var q=new ConcurrentLinkedQueue<>();
            if((mask&(1<<i))!=0)q.add(other);
            queues.add(q);
        }
        queues.get(3).add(item);
        queues.get(3).add(other);
        var pool=new ArrayList<Runnable>();
        Runnable consumer=new Runnable() {
            public void run() {
                for(int i=0;i<4;i++) {
                    // A priority zero arrival after the lane was checked must not restart the scan.
                    if(i==arrival)queues.getFirst().add(other);
                    var first=Borrow.poll(queues.get(i));
                    if(first!=null) {
                        expect(first==item && i==3);
                        Handoff.wanted.done=true;
                        break;
                    }
                }
                Borrow.execute(pool::add,this);
            }
        };
        reset(consumer);
        Borrow.execute(pool::add,consumer);
        Borrow.close();
        boolean owned=mask==0 && arrival!=0;
        expect(Borrow.choice==(owned?6:7) && pool.size()==1 && pool.getFirst()==consumer);
        expect(queues.get(3).contains(item)!=owned);
        for(int i=0;i<4;i++)
            expect(queues.get(i).stream().filter(v->v==other).count()==
                    ((mask>>i)&1)+(i==3?1:0)+(i==0 && arrival!=4?1:0));
        masks++;
    }
    public static void main(String[] args) throws InterruptedException {
        for(int mask=0;mask<16;mask++)for(int arrival=0;arrival<5;arrival++)lanes(mask,arrival);
        var pool=new ArrayList<Runnable>();
        Runnable forbidden=()->{throw new AssertionError();};
        reset(forbidden);
        Thread worker=new Thread(()->Borrow.execute(pool::add,forbidden));
        worker.start();worker.join();
        expect(pool.size()==1 && Borrow.choice==3);
        Handoff.wanted.done=true;
        Borrow.execute(pool::add,forbidden);
        expect(pool.size()==2 && Borrow.choice==4);
        Borrow.close();
        reset(forbidden);
        Handoff.extra=System.nanoTime();
        Borrow.execute(pool::add,forbidden);
        expect(pool.size()==3 && Borrow.choice==4);
        Borrow.close();
        Runnable error=()->{throw new RejectedExecutionException();};
        reset(error);
        try {
            Borrow.execute(pool::add,error);
            throw new AssertionError();
        } catch(IllegalStateException e) {
            expect(Handoff.disabled && !Borrow.inside && e.getCause() instanceof RejectedExecutionException);
        }
        Borrow.close();
        System.out.println(masks+" queue cases plus owner, late, deadline, rejection checks passed");
    }
}
