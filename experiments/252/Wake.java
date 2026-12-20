package chronon.live;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

/** One request, one optional waiter. The sorter does not need the server to release a lock. */
class Wake {
    static final boolean clock=Boolean.getBoolean("clock252");
    volatile boolean done;
    private volatile CountDownLatch waiter;

    final void signal() {
        done=true;
        CountDownLatch latch=waiter;
        if(latch!=null && !clock)latch.countDown();
    }

    // Only the server reads and writes these counters. Audit instrumentation consumes them.
    static int result;
    static long elapsed;
    final long pause(long start) {
        CountDownLatch latch=new CountDownLatch(1);
        waiter=latch;
        // Order the registration before the second read, including in the clock placebo.
        long left=start+Handoff.LIMIT-System.nanoTime();
        try {
            if(done)result=1;
            else if(left<=0)result=2;
            else result=latch.await(left,TimeUnit.NANOSECONDS)?3:4;
        } catch(InterruptedException e) {
            Thread.currentThread().interrupt();
            Handoff.disable();
            throw new IllegalStateException("interrupted mailbox wait",e);
        }
        return elapsed=System.nanoTime()-start;
    }
}
