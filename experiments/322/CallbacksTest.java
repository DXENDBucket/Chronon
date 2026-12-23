package chronon.live;

import java.util.*;
import java.util.concurrent.*;

public final class CallbacksTest {
    static void check(boolean x) { if (!x) throw new AssertionError(); }
    static List<Integer> trace(Queue<Runnable> q) throws Exception {
        List<Integer> log=new ArrayList<>();
        var result=new CompletableFuture<Void>();
        var cancelled=new CompletableFuture<Void>();
        var failed=new CompletableFuture<Void>();
        var done=result.thenRunAsync(()->log.add(2),q::add);
        cancelled.thenRunAsync(()->log.add(77),q::add);
        failed.thenRunAsync(()->log.add(88),q::add);
        q.add(()->{check(!Thread.holdsLock(q));log.add(1);q.add(()->log.add(4));});
        Thread writer=new Thread(()->{
            cancelled.cancel(false);
            failed.completeExceptionally(new IllegalArgumentException());
            result.complete(null);
        });
        writer.start();
        writer.join();
        check(q.size()==2 && !done.isDone());
        q.offer(()->log.add(3));
        while(!q.isEmpty()){
            Runnable r=q.peek();check(r==q.poll());r.run();
        }
        check(done.isDone() && !done.isCompletedExceptionally() && q.poll()==null);
        return log;
    }
    static void stress() throws Exception {
        var q=new Callbacks<Integer>();
        var pool=Executors.newFixedThreadPool(3);
        try {
            List<Future<?>> writers=new ArrayList<>();
            for(int k=0;k<3;k++){
                final int group=k;
                writers.add(pool.submit(()->{for(int i=0;i<50000;i++)q.add(group*50000+i);}));
            }
            int[] next=new int[3];
            long end=System.nanoTime()+10_000_000_000L;
            for(int count=0;count<150000;){
                Integer x=q.poll();
                if(x==null){check(System.nanoTime()<end);Thread.yield();continue;}
                check(x%50000==next[x/50000]++);
                count++;
            }
            for(var w:writers)w.get();
            check(q.isEmpty());
        } finally {pool.shutdownNow();}
    }
    public static void main(String[] args) throws Exception {
        var baseline=trace(new ConcurrentLinkedQueue<>());
        check(baseline.equals(List.of(1,2,3,4)) && trace(new Callbacks<>()).equals(baseline));
        stress();
        var q=new Callbacks<Integer>();
        try {q.offer(null);throw new AssertionError();}catch(NullPointerException ok){}
        for(int i=0;i<2003;i++)q.add(i);
        int forced=Math.max(0,q.size()-2000);
        for(int i=0;i<forced;i++)check(i==q.poll());
        check(q.size()==2000 && q.peek()==3);
        var capped=new ArrayBlockingQueue<Integer>(2000);
        capped.addAll(q);
        check(!capped.offer(2003) && q.offer(2003));
        // A snapshot iterator cannot be substituted at a public site that removes through it.
        var it=q.iterator();it.next();
        try {it.remove();throw new AssertionError();}catch(UnsupportedOperationException expected){}
        System.out.println("order "+baseline+", 150000 concurrent offers, quota, capacity and iterator checked");
    }
}
