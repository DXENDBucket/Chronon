package chronon.live;

import java.io.PrintWriter;
import java.io.IOException;
import java.lang.management.ManagementFactory;
import com.sun.management.ThreadMXBean;

/** Disposable installation only. No game writes or calls to the recipe implementation. */
final class Scope {
    static { System.load(java.nio.file.Path.of("counter.dll").toAbsolutePath().toString()); }
    static native long cycles();
}

final class Probe {
    static long cycles,payload;
    static final ThreadMXBean bean=(ThreadMXBean)ManagementFactory.getThreadMXBean();
    static final String[] keys="step,time,begin,wall,cpu,alloc,heap,queue,host,engine,checks,hash,stone,slate,coal,bricks,deep,records,active,cycles,players,copper,probes,groups,topology,payload,taken,sent,blocked,offline,cancelled,stateCalls".split(",");
    static final long[][] rows=new long[768][keys.length];
    static int n;
    static long cpu,allocation,epoch;

    static void begin() {
        if(n==rows.length) return;
        payload=0;
        cycles=Scope.cycles();
        cpu=bean.getCurrentThreadCpuTime();
        allocation=bean.getThreadAllocatedBytes(Thread.currentThread().threadId());
    }

    static void end(Engine e,long start,long mid,long stop) {
        if(n==rows.length || n==0 && e.inventory().quantity(0)==0) return;
        if(n==0) epoch=start;
        var r=rows[n++];
        r[0]=n;
        r[1]=e.time();
        r[2]=start-epoch;
        r[3]=stop-start;
        r[4]=bean.getCurrentThreadCpuTime()-cpu;
        r[5]=bean.getThreadAllocatedBytes(Thread.currentThread().threadId())-allocation;
        r[6]=Runtime.getRuntime().totalMemory()-Runtime.getRuntime().freeMemory();
        r[7]=e.queue();
        r[8]=mid-start;
        r[9]=stop-mid;
        r[10]=e.checks;
        r[11]=e.fold;
        var ledger=e.inventory();
        for(int i=0;i<5;i++) r[12+i]=ledger.quantity(i);
        r[17]=ledger.records();
        r[18]=ledger.active();
        r[19]=Scope.cycles()-cycles;
        r[20]=e.game.players();
        if(e.checks>0) {
            r[21]=e.trunks.cells;
            r[22]=e.trunks.probes;
            r[23]=e.trunks.components;
            r[24]=e.topology;
            r[25]=payload;
            r[26]=e.taken;
            r[27]=e.sent;
            r[28]=e.blocked;
            r[29]=e.offline;
            r[30]=e.cancelled;
            r[31]=e.stateCalls;
        }
        if(n==rows.length) {
            try(var out=new PrintWriter("factory.csv","UTF-8")) {
                out.println(String.join(",",keys));
                for(var line:rows) {
                    for(int i=0;i<line.length;i++) {
                        if(i!=0) out.print(',');
                        out.print(line[i]);
                    }
                    out.println();
                }
                if(out.checkError()) throw new IllegalStateException("csv");
            } catch(IOException ex) { throw new IllegalStateException(ex); }
            System.out.println("LIVE measured "+n);
        }
    }
}
