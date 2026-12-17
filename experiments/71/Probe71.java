import java.util.SplittableRandom;

public final class Probe71 implements Line71.Hooks {
    static final class Early extends Line71.Wheel {
        Early(int n) { super(n); }
        @Override int turn(int i) { return now; }
    }
    static final class Snapshot extends Line71.Wheel {
        Snapshot(int n) { super(n); }
        @Override void visit(Hooks h) {
            long[] slot=slots[now&7];
            for (int w=0;w<slot.length;w++) for (long bits=slot[w];bits!=0;bits&=bits-1) {
                cursor=w*64+Long.numberOfTrailingZeros(bits);
                attempt(cursor,h);
            }
        }
    }

    private final int[] journal;
    private final SplittableRandom rng;
    private final boolean reference,demo;
    private int pos,first=-1,events,commits,seen=-1;
    private long hash=1;

    private Probe71(int[] journal,boolean reference,int seed) {
        this.journal=journal;
        this.reference=reference;
        demo=seed==0;
        rng=new SplittableRandom(seed);
    }

    private void add(int v) {
        if (reference) journal[pos]=v;
        else if (journal[pos]!=v && first<0) first=pos;
        hash=hash*31+v;
        pos++;
    }

    // All fields pack injectively: qty/out <=64, work <=8, three booleans.
    private void observe(Line71 m,int tag) {
        add(tag);
        for (int i=0;i<m.n;i++) {
            int p=m.work(i);
            if (p<0 || p>8 || m.qty(i)==0 && p!=0) throw new AssertionError("progress");
            add(m.qty(i)+(m.output(i)<<7)+(p<<14)+(m.powered(i)?1<<18:0)
                    +(m.dirty(i)?1<<19:0)+(m.sinkDirty(i)?1<<20:0));
        }
    }

    private void edit(Line71 m,int i) {
        switch (rng.nextInt(12)) {
            case 0 -> m.power(i,!m.powered(i));
            case 1 -> m.takeOrFill(i,64);
            case 2,3 -> m.takeOrFill(i,0);
            case 4 -> m.put(i,0);
            case 5 -> m.replace(i,3);
            case 6 -> m.replaceBarrel(i,rng.nextInt(3));
            case 7,8 -> m.save(i);
            default -> m.put(i,rng.nextInt(1,20));
        }
    }

    public boolean cancel(Line71 m,int i) {
        events++;
        observe(m,i);
        if (demo && i==0) {
            seen=m.work(1);
            m.takeOrFill(1,0);
        }
        if (!demo) {
            edit(m,rng.nextBoolean()?i:rng.nextInt(m.n));
            edit(m,rng.nextInt(m.n));
        }
        boolean cancel=!demo && rng.nextInt(8)==0;
        observe(m,cancel?-2:-3);
        return cancel;
    }

    public void finished(Line71 m,int i) {
        commits++;
        observe(m,-4-i);
        if (!demo) edit(m,rng.nextInt(m.n));
        observe(m,-4-m.n);
    }

    private void run(Line71 m,int job,int seed,int arm,int[] counts) {
        for (int i=0;i<m.n;i++) {
            m.power(i,true); m.put(i,16); m.save(i);
        }
        if (demo) m.takeOrFill(1,64);
        for (int t=1;t<=(demo?8:128);t++) {
            if (!demo) for (int k=0;k<4;k++) edit(m,rng.nextInt(m.n));
            observe(m,-5-m.n);
            m.tick(this);
            observe(m,-6-m.n);
            if (reference) counts[t]=pos;
            else if (pos!=counts[t] && first<0) first=Math.min(pos,counts[t]);
            if (arm<3 && first!=-1) throw new AssertionError("divergence "+job+" "+seed+" "+t+" "+first);
        }
        if (arm>=3 && first<0) throw new AssertionError("mutant survived");
        System.out.println(job+","+seed+","+m.n+","+arm+","+events+","+commits+","+seen+","+first+","+hash);
    }

    private static void checkFailure(Line71 m) {
        var hooks=new Line71.Hooks() {
            public boolean cancel(Line71 w,int i) { return false; }
            public void finished(Line71 w,int i) {}
        };
        m.power(0,true); m.put(0,1); m.tick(hooks); m.save(0);
        try { m.replace(0,65); throw new AssertionError(); }
        catch (IllegalArgumentException ok) {}
        try { m.replaceBarrel(0,-1); throw new AssertionError(); }
        catch (IllegalArgumentException ok) {}
        if (m.qty(0)!=1 || m.work(0)!=1 || m.dirty(0) || m.sinkDirty(0)
                || m.owner[0]!=0 || m.sink[0]!=0) throw new AssertionError("invalid write");
        for (int t=1;t<8;t++) m.tick(hooks);
        if (m.output(0)!=1 || m.qty(0)!=0) throw new AssertionError("lost scheduling");
    }

    public static void main(String[] args) {
        checkFailure(new Line71.Eager(1));
        checkFailure(new Line71.Projected(1));
        checkFailure(new Line71.Wheel(1));
        int job=Integer.parseInt(args[0]);
        System.out.println("job,seed,n,arm,events,commits,seen,first,hash");
        int[] journal=new int[128*130*(4*129+2)];
        for (int k=0;k<=24;k++) {
            int n=k==0?2:new int[]{63,64,65,129}[(k-1)%4],seed=k==0?0:k+24*job;
            int[] counts=new int[129];
            Line71[] arms={new Line71.Eager(n),new Line71.Projected(n),new Line71.Wheel(n)};
            for (int a=0;a<3;a++) new Probe71(journal,a==0,seed).run(arms[a],job,seed,a,counts);
            if (k==0) {
                new Probe71(journal,false,seed).run(new Early(n),job,seed,3,counts);
                new Probe71(journal,false,seed).run(new Snapshot(n),job,seed,4,counts);
            }
        }
    }
}
