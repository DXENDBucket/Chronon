package chronon.live;

import java.lang.management.*;
import java.util.concurrent.ConcurrentHashMap;

/** Diagnostic only. No park, sleep or spin on any game thread. */
final class Inside {
    static final ThreadMXBean mx=ManagementFactory.getThreadMXBean();
    record Turn(int site,int task,long begin,long cpu) {}
    static final ConcurrentHashMap<Long,Turn> active=new ConcurrentHashMap<>();

    static void start() {
        if(!mx.isCurrentThreadCpuTimeSupported() || !mx.isThreadCpuTimeEnabled())throw new IllegalStateException("cpu");
        Thread.ofPlatform().daemon().name("Chronon-260").start(()->{
            try {
                while(Visit.tick>0 && Visit.tick<=240) {
                    Thread.sleep(4);
                    for(var p:active.entrySet())sample(p.getKey(),p.getValue());
                }
                Visit.event("samplingEnd",0,0,0,0);
            } catch(InterruptedException ex) { Thread.currentThread().interrupt(); }
        });
    }
    static void track(int x,int task,int target,int kind) {
        if(target!=11)return;
        long id=Thread.currentThread().threadId();
        if(kind==2) {
            long start=System.nanoTime();
            if(active.putIfAbsent(id,new Turn(x,task,start,mx.getCurrentThreadCpuTime()))!=null)
                throw new IllegalStateException("nested generation");
        } else if(kind==3) {
            long elapsed=mx.getCurrentThreadCpuTime();
            Turn t=active.remove(id);
            if(t!=null && t.task==task)
                Visit.event("worker",x,task,elapsed-t.cpu,System.nanoTime()-t.begin);
        }
    }
    static String stack(ThreadInfo info) {
        if(info==null)return "unknown";
        var out=new StringBuilder(info.getThreadState().name());
        for(var e:info.getStackTrace()) {
            String name=e.getClassName();
            int i=name.indexOf('/');
            out.append('|').append(i<0?name:name.substring(0,i)).append('.').append(e.getMethodName());
        }
        return out.toString().replace(',','_');
    }
    static void sample(long tid,Turn t) {
        long b=System.nanoTime();
        if(b-t.begin<4_000_000L)return;
        var info=mx.getThreadInfo(tid,28);
        if(info==null)return;
        long owner=info.getLockOwnerId();
        var other=owner>0?mx.getThreadInfo(owner,20):null;
        if(active.get(tid)!=t)return;
        String key="stack|"+stack(info)+(other==null?"":"|by|"+stack(other));
        Visit.event(key,t.site,t.task,b-Visit.zero,owner);
    }
}
