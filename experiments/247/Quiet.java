package chronon.live;
import java.io.*;

/** Count full post-input epilogues separately. Sampling here starts after the last 214 interval. */
final class Quiet {
    static int turn;
    static long now,bytes;
    static final StringBuilder rows=new StringBuilder();

    static void after(int index) {
        if(index!=768 || turn>768)return;
        if(turn==0)Handoff.boundary(0);
        if(Handoff.disabled || Handoff.audit)throw new IllegalStateException("unsafe handoff");
        long t=System.nanoTime();
        long a=Probe.bean.getThreadAllocatedBytes(Thread.currentThread().threadId());
        if(turn>0)rows.append(turn).append(',').append(t-now).append(',').append(a-bytes).append('\n');
        now=t;bytes=a;
        if(++turn!=769)return;
        try(var out=new PrintWriter("tail247.csv","UTF-8")){
            out.println("tail,span,alloc");
            out.print(rows);
            if(out.checkError())throw new IOException();
        }catch(IOException e){throw new UncheckedIOException(e);}
        System.out.println("QUIET tail 768");
    }
}
