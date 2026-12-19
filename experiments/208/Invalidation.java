package chronon.fuse;

import java.util.Arrays;
import java.util.function.Consumer;

/**
 * Synchronous mutation capability for one 201 D plan. The host owns all storage and must expose
 * no other mutable references. Each successful transfer moves one plain item with the two writes
 * confirmed. P/W reread authoritative stock. D also trusts unit deltas and needs no fresh reads.
 */
public final class Invalidation {
    public interface Host extends Plan.Source {
        void transfer(int from,int to);
        int fresh(int lane);
        void invalidateAll();
    }

    private static final int SIZE=8192;
    private final Thread thread=Thread.currentThread();
    private final Plan plan;
    private final Host host;
    private final char mode;
    private final int[] seen=new int[SIZE];
    private final long[] bits=new long[SIZE/64];
    private final int[] dirty=new int[SIZE/64];
    private int n;
    private Handle current;
    private boolean writing,failed;
    public long pages,touched,rereads,revokes;

    public Invalidation(Plan plan,Host host,String mode) {
        require(mode.length()==1 && "FPWD".contains(mode),"unknown range strategy");
        require(plan.describe().startsWith("requested=D effective=D "),"requires pure terminal D");
        this.plan=plan;
        this.host=host;
        this.mode=mode.charAt(0);
        // A replacement host must seed its own mirror, even if its plan already had one.
        plan.revoke();
    }

    private static void require(boolean ok,String message) {
        if (!ok) throw new IllegalStateException(message);
    }

    private void idle() {
        require(Thread.currentThread()==thread && current==null,"wrong thread or reentry");
    }

    public int remember(int i,int total) {
        idle();
        seen[i]=total;
        return total;
    }

    public void produced(int i) {
        idle();
        seen[i]++;
        plan.changed(i,1);
    }

    private void mark(int i) {
        int page=i>>>6;
        if (bits[page]==0) dirty[n++]=page;
        bits[page]|=1L<<i;
    }

    public final class Handle {
        private Handle() {}
        public void transfer(int from,int to) {
            require(Thread.currentThread()==thread && current==this && !writing && !failed,"expired or nested grant");
            require(from!=to && from>=0 && from<SIZE && to>=0 && to<SIZE,"invalid pair");
            writing=true;
            try {
                host.transfer(from,to);
                if (mode=='D') {
                    plan.changed(from,-1);
                    plan.changed(to,1);
                } else if (mode!='F') {
                    mark(from);
                    mark(to);
                }
            } catch (RuntimeException | Error e) {
                failed=true;
                throw e;
            } finally { writing=false; }
        }
    }

    private void revoke() {
        revokes++;
        plan.revoke();
        host.invalidateAll();
    }

    private void refresh() {
        if (mode=='F') {
            revoke();
            return;
        }
        pages+=n;
        boolean rebuild=false;
        for (int k=0;k<n;k++) {
            int page=dirty[k];
            touched+=Long.bitCount(bits[page]);
            long remaining=mode=='P'?-1L:bits[page];
            for (;remaining!=0;remaining&=remaining-1) {
                int i=(page<<6)+Long.numberOfTrailingZeros(remaining);
                int next=host.fresh(i);
                require(next>=0 && next<=27*64,"invalid stock");
                rereads++;
                int delta=next-seen[i];
                seen[i]=next;
                if (delta==1 || delta==-1) plan.changed(i,delta);
                else if (delta!=0) rebuild=true;
            }
            bits[page]=0;
        }
        n=0;
        if (rebuild) revoke();
    }

    public void run(Consumer<Handle> action) {
        idle();
        failed=false;
        current=new Handle();
        try {
            action.accept(current);
            require(!failed,"host transfer failed");
            writing=true;
            refresh();
        } catch (RuntimeException | Error e) {
            // A failed host write may have partially committed. Never replay it here.
            writing=true;
            Arrays.fill(bits,0);
            n=0;
            revoke();
            throw e;
        } finally {
            current=null;
            writing=false;
        }
    }
}
