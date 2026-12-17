/**
 * Isolated native model. Slot order is authoritative. All mutable state is accessed
 * through this API, including reads from listeners. No recursive tick dispatch.
 */
abstract class Line71 {
    interface Hooks {
        boolean cancel(Line71 world,int i);
        void finished(Line71 world,int i);
    }
    final int n;
    final int[] input,out,owner,sink;
    final boolean[] on,changed,stored;
    int now,cursor;
    private boolean dispatch;

    Line71(int n) {
        if (n<=0) throw new IllegalArgumentException();
        this.n=n;
        cursor=n;
        input=new int[n]; out=new int[n]; owner=new int[n]; sink=new int[n];
        on=new boolean[n]; changed=new boolean[n]; stored=new boolean[n];
    }

    abstract int work(int i);
    abstract void anchor(int i,int work);
    abstract boolean dirty(int i);
    abstract void saved(int i);
    abstract void update(int i);
    abstract void visit(Hooks hooks);

    final int qty(int i) { return input[i]; }
    final int output(int i) { return out[i]; }
    final boolean powered(int i) { return on[i]; }
    final boolean sinkDirty(int i) { return stored[i]; }
    final int time() { return now; }
    final void save(int i) {
        saved(i);
        changed[i]=stored[i]=false;
    }
    final void power(int i,boolean value) {
        if (on[i]==value) return;
        int p=work(i);
        on[i]=value;
        anchor(i,p);
        update(i);
    }

    private static void count(int value) {
        if (value<0 || value>64) throw new IllegalArgumentException("stack");
    }
    final void put(int i,int value) {
        count(value);
        int p=(value==0 || input[i]==0) ? 0 : work(i);
        input[i]=value;
        changed[i]=true;
        anchor(i,p);
        update(i);
    }
    final void takeOrFill(int i,int value) {
        count(value);
        out[i]=value;
        stored[i]=true;
        update(i);
    }
    final void replaceBarrel(int i,int value) {
        count(value);
        sink[i]=Math.incrementExact(sink[i]);
        takeOrFill(i,value);
    }
    final void replace(int i,int value) {
        count(value);
        owner[i]=Math.incrementExact(owner[i]);
        input[i]=0;
        put(i,value);
    }
    final void tick(Hooks hooks) {
        if (dispatch || now>=Integer.MAX_VALUE-9) throw new IllegalStateException("tick");
        dispatch=true;
        now++;
        cursor=-1;
        visit(hooks);
        cursor=n;
        dispatch=false;
    }

    // Only run after progress reaches 8 and one output slot has room.
    final void attempt(int i,Hooks hooks) {
        int old=owner[i],target=sink[i];
        if (!hooks.cancel(this,i) && old==owner[i] && target==sink[i] && on[i]
                && work(i)==8 && input[i]>0 && out[i]<64) {
            input[i]--;
            out[i]++;
            anchor(i,0);
            stored[i]=changed[i]=true;
            hooks.finished(this,i);
        }
        update(i);
    }

    static final class Eager extends Line71 {
        private final int[] p;
        Eager(int n) { super(n); p=new int[n]; }
        int work(int i) { return p[i]; }
        void anchor(int i,int value) { p[i]=value; }
        void update(int i) {}
        boolean dirty(int i) { return changed[i]; }
        void saved(int i) {}
        void visit(Hooks hooks) {
            for (int i=0;i<n;i++) {
                cursor=i;
                if (on[i] && input[i]>0) {
                    if (p[i]<8) { p[i]++; changed[i]=true; }
                    if (p[i]==8 && out[i]<64) attempt(i,hooks);
                }
            }
        }
    }

    /** When running, clock is the opportunity at which work first reaches 8.
     *  When paused it is the frozen progress itself. */
    static class Projected extends Line71 {
        private final int[] clock,atSave;
        final int[] due;
        Projected(int n) {
            super(n);
            clock=new int[n]; atSave=new int[n]; due=new int[n];
        }
        int turn(int i) { return i<=cursor ? now : now-1; }
        int work(int i) {
            if (input[i]==0) return 0;
            return on[i] ? 8-Math.max(0,clock[i]-turn(i)) : clock[i];
        }
        void anchor(int i,int value) { clock[i]=on[i] ? turn(i)+(8-value) : value; }
        boolean dirty(int i) { return changed[i] || atSave[i]!=work(i); }
        void saved(int i) { atSave[i]=work(i); }

        void update(int i) {
            int next=on[i] && input[i]>0 && out[i]<64 ? Math.max(turn(i)+1,clock[i]) : 0;
            if (next!=due[i]) {
                move(i,due[i],next);
                due[i]=next;
            }
        }
        void move(int i,int old,int next) {}
        void visit(Hooks hooks) {
            for (int i=0;i<n;i++) if (due[i]==now) {
                cursor=i;
                attempt(i,hooks);
            }
        }
    }

    /** At most eight opportunities until the next possible event.
     *  Always reload the live word after returning from a callback. */
    static class Wheel extends Projected {
        final long[][] slots;
        Wheel(int n) { super(n); slots=new long[8][(n+63)>>>6]; }
        @Override void move(int i,int old,int next) {
            if (old!=0) slots[old&7][i>>>6]&=~(1L<<i);
            if (next!=0) slots[next&7][i>>>6]|=1L<<i;
        }
        @Override void visit(Hooks hooks) {
            long[] words=slots[now&7];
            for (int w=0;w<words.length;w++) {
                long mask=-1L,bits;
                while ((bits=words[w]&mask)!=0) {
                    int bit=Long.numberOfTrailingZeros(bits);
                    mask=(-2L)<<bit;
                    int i=(w<<6)+bit;
                    if (due[i]!=now) throw new AssertionError("stale deadline");
                    cursor=i;
                    attempt(i,hooks);
                }
            }
        }
    }
}
