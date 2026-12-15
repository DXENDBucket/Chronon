package research.deadlines;

import static dev.chronon.api.schedule.TickScheduler.SLEEP;

/** Experiment only. Fixed registration ranks, independent tasks, deadlines 1..127 ticks away. */
final class Wheel {
    private static final int MASK=127;
    private final long[][] byTick;
    private final int[] counts=new int[MASK+1];
    int pending;

    Wheel(int n) {
        byTick=new long[MASK+1][(n+63)>>>6];
    }

    long next(long now) {
        if (pending==0) return SLEEP;
        for (int i=0;i<=MASK;i++) if (counts[(int)(now+i)&MASK]>0) return now+i;
        throw new AssertionError("missing deadline");
    }

    void step(Switching w, Switching.Frame f, int k) {
        // Reject unsupported future slots before publishing any input.
        for (int j=0;j<k;j++) if (f.commands[j]>MASK) throw new IllegalArgumentException("horizon");
        w.event=true;
        w.calls=w.completed=w.cancelled=w.maintenance=0;
        w.hash=1;
        w.migration=0;
        int slot=(int)w.tick & MASK;
        long[] ready=byTick[slot];
        for (int j=0;j<k;j++) {
            int id=f.ids[j];
            w.input[id]=f.commands[j]+1;
            ready[id>>>6]|=1L<<id;
        }
        // Merge writes with the current bucket, including cancellations at the deadline.
        for (int word=0;word<ready.length;word++) {
            long bits=ready[word];
            if (bits==0) continue;
            ready[word]=0;
            while (bits!=0) {
                int id=(word<<6)+Long.numberOfTrailingZeros(bits);
                bits&=bits-1;
                long old=w.due[id];
                w.execute(id);
                long due=w.due[id];
                if (old==due) continue;
                if (old!=SLEEP) {
                    int prev=(int)old & MASK;
                    if (old!=w.tick) byTick[prev][word]&=~(1L<<id);
                    counts[prev]--;
                    pending--;
                }
                if (due!=SLEEP) {
                    int target=(int)due & MASK;
                    byTick[target][word]|=1L<<id;
                    counts[target]++;
                    pending++;
                }
            }
        }
        if (counts[slot]!=0) throw new AssertionError("overdue");
        w.tick++;
    }

    void check(Switching w,int expected,long first) {
        if (pending!=expected || next(w.tick)!=first) throw new AssertionError("wheel queue");
    }

    public static void main(String[] args) {
        Switching w=new Switching(Switching.Policy.SCAN,257,true);
        Wheel queue=new Wheel(257);
        Switching.Frame f=new Switching.Frame(4,4);
        f.ids[0]=1; f.ids[1]=64; f.ids[2]=256; f.ids[3]=64;
        f.commands[0]=1; f.commands[1]=8; f.commands[2]=128; f.commands[3]=127;
        try {
            queue.step(w,f,4);
            throw new AssertionError("accepted 128");
        } catch (IllegalArgumentException ok) {
            if (w.tick!=0 || w.input[1]!=0 || queue.pending!=0) throw new AssertionError("partial write");
        }
        f.commands[2]=70;
        queue.step(w,f,4);
        if (w.calls!=3 || w.trace[0]!=1 || w.trace[1]!=64 || w.trace[2]!=256) throw new AssertionError("order");
        f.commands[0]=Switching.CANCEL;
        queue.step(w,f,1);
        if (w.cancelled!=1 || w.completed!=0) throw new AssertionError("tie");
        queue.check(w,2,70);
        int done=0;
        for (int t=2;t<256;t++) {
            queue.step(w,f,0);
            done+=w.completed;
        }
        queue.check(w,0,SLEEP);
        if (done!=2 || w.value[64]!=257 || w.value[256]!=257) throw new AssertionError("wrap");
        System.out.println("Wheel boundary checks OK");
    }
}
