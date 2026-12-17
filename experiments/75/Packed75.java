import java.util.Arrays;

/**
 * One authoritative state per equal run or per slot. Only the pure, non-cancellable
 * ordered digest is supported while compressed. Exit before allowing external code.
 */
final class Packed75 {
    static final int INPUT=127,OUT=127<<7,WORK=15<<14,POWER=1<<18,DIRTY=1<<19,STORED=1<<20;
    final int n,width,shift;
    private final int[] value;
    private final int[][] pages;
    private final long mul,scale,add;
    private boolean authoritative=true;
    private int now;
    int expanded,changes,made;
    long hash;

    static int pack(int in,int out,int work,boolean on,boolean dirty,boolean sink) {
        if (in<0 || in>64 || out<0 || out>64 || work<0 || work>8 || in==0 && work!=0)
            throw new IllegalArgumentException("state");
        return in | out<<7 | work<<14 | (on?POWER:0) | (dirty?DIRTY:0) | (sink?STORED:0);
    }
    static int read(Line71 w,int i) {
        return pack(w.qty(i),w.output(i),w.work(i),w.powered(i),w.dirty(i),w.sinkDirty(i));
    }
    static void valid(int state) {
        if (state!=pack(state&INPUT,(state&OUT)>>>7,(state&WORK)>>>14,
                    (state&POWER)!=0,(state&DIRTY)!=0,(state&STORED)!=0))
            throw new IllegalArgumentException("bits");
    }

    Packed75(int n,int width,int initial) {
        this(n,width,initial,0);
    }
    Packed75(int n,int width,int initial,int completed) {
        if (completed<0 || completed>Integer.MAX_VALUE-9) throw new IllegalArgumentException("clock");
        now=completed;
        if (n<=0 || width<=0 || Integer.bitCount(width)!=1 || n%width!=0)
            throw new IllegalArgumentException("whole pages only");
        valid(initial);
        this.n=n;
        this.width=width;
        shift=Integer.numberOfTrailingZeros(width);
        value=new int[n/width];
        Arrays.fill(value,initial);
        pages=new int[value.length][];
        long m=1,a=0,s=0;
        for (int i=0;i<width;i++) {
            m=961*m;
            a=961*a+32L*i;
            s=961*s+32;
        }
        mul=m; add=a; scale=s;
    }

    private void requireOpen() {
        if (!authoritative) throw new IllegalStateException("authority transferred");
    }
    private int page(int i) {
        requireOpen();
        if (i<0 || i>=n) throw new IndexOutOfBoundsException();
        return i>>>shift;
    }
    int get(int i) {
        int p=page(i);
        return pages[p]==null ? value[p] : pages[p][i&(width-1)];
    }
    void write(int i,int state) {
        int p=page(i);
        valid(state);
        int[] slots=pages[p];
        if (slots==null) {
            if (value[p]==state) return;
            slots=new int[width];
            Arrays.fill(slots,value[p]);
            pages[p]=slots;
            expanded++;
            changes++;
        }
        slots[i&(width-1)]=state;
    }
    void compact() {
        requireOpen();
        outer: for (int p=0;p<value.length;p++) {
            int[] slots=pages[p];
            if (slots==null) continue;
            int state=slots[0];
            for (int i=1;i<width;i++) if (slots[i]!=state) continue outer;
            value[p]=state;
            pages[p]=null;
            expanded--;
            changes++;
        }
    }

    // STORE dirtiness is sticky. Work saturates while output is full.
    static int advance(int state) {
        if ((state&POWER)==0 || (state&INPUT)==0) return state;
        if ((state&WORK)<(8<<14)) state=(state+(1<<14))|DIRTY;
        if ((state&WORK)==(8<<14) && (state&OUT)<(64<<7))
            state=((state&~WORK)+127)|DIRTY|STORED;
        return state;
    }
    void tick() {
        requireOpen();
        if (now>=Integer.MAX_VALUE-9) throw new IllegalStateException("tick");
        now++;
        long h=1;
        int count=0;
        for (int p=0;p<value.length;p++) {
            int base=p<<shift;
            int[] slots=pages[p];
            if (slots==null) {
                int old=value[p],next=advance(old);
                value[p]=next;
                if (((old^next)&INPUT)!=0) {
                    h=mul*h+add+scale*base;
                    count+=width;
                }
            } else {
                for (int j=0;j<width;j++) {
                    int old=slots[j],next=advance(old);
                    slots[j]=next;
                    if (((old^next)&INPUT)!=0) {
                        h=961*h+32L*(base+j);
                        count++;
                    }
                }
            }
        }
        hash=h;
        made=count;
    }

    // Whole-model handover at a tick boundary. No references to the old representation escape.
    Line71.Eager open() {
        requireOpen();
        var w=new Line71.Eager(n);
        w.now=now;
        for (int i=0;i<n;i++) {
            int v=get(i);
            w.input[i]=v&INPUT;
            w.out[i]=(v&OUT)>>>7;
            w.on[i]=(v&POWER)!=0;
            w.anchor(i,(v&WORK)>>>14);
            w.changed[i]=(v&DIRTY)!=0;
            w.stored[i]=(v&STORED)!=0;
        }
        authoritative=false;
        return w;
    }
}
