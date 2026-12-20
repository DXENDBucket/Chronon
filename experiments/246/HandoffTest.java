package chronon.live;
import java.util.concurrent.CountDownLatch;
import static chronon.live.Handoff.*;

/** Controllable publishers. No game clock, server, or synthetic feedback in production code. */
public class HandoffTest {
    static final Object host=new Object(), port=new Object();
    static void check(boolean x){if(!x)throw new AssertionError();}
    static void begin(long an,long ao) {
        enter(host,an,ao);
        before(host);
        feedback(port);
        after(true,host);
    }
    public static void main(String[] args) throws InterruptedException {
        check(on && audit);
        bind(port);
        feedback(port);
        check(wanted==null);
        begin(Long.MAX_VALUE,Long.MAX_VALUE);
        before(host);check(arm==1);after(true,host);end();
        begin(0,0);before(host);check(arm==2);after(false,host);end();
        begin(0,Long.MAX_VALUE);
        claim(port);returned();
        before(host);check(arm==3);after(false,host);end();
        begin(0,Long.MAX_VALUE);
        var old=wanted;
        var start=new CountDownLatch(1);
        var resume=new CountDownLatch(1);
        Thread worker=Thread.ofPlatform().start(()->{
            claim(port);
            start.countDown();
            try {resume.await();}catch(InterruptedException e){throw new AssertionError(e);}
            returned();
        });
        start.await();
        before(host);check(arm==5 && !old.done);
        feedback(port);
        after(true,host);
        var next=wanted;
        resume.countDown();worker.join();
        check(old.done && !next.done && next!=old);
        claim(new Object());returned();check(!next.done);
        before(new Object());check(!outer && wanted==next);
        before(host);check(arm==5);after(false,host);end();
        check(!disabled && stats[5]==2 && stats[10]==1 && stats[13]>=2*LIMIT);
        begin(0,Long.MAX_VALUE);
        before(host);before(host);
        check(disabled && wanted==null && loop==null);
        disabled=false;
        enter(host,0,Long.MAX_VALUE);
        before(host);feedback(port);feedback(port);
        check(disabled && wanted==null && loop==null);
        System.out.println("OK");
    }
}
