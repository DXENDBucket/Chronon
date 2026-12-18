package line;

import chronon.host.*;
import java.util.*;

/** Separate world, listener, physical write log and state instance for each policy. */
public final class Exercise implements Gate,Ports {
    final int[] a=new int[8],b=new int[8],reserve=new int[8];
    final int before,after;
    final StringBuilder log=new StringBuilder();
    int power,turn,moves,swaps,events,early,later;
    Frame saved;

    Exercise(int x,int y) {
        before=x;
        after=y;
        Arrays.fill(reserve,64);
    }
    static void require(boolean ok) { if (!ok) throw new AssertionError(); }
    public int input(int i) { return a[i]; }
    public int output(int i) { return b[i]; }
    public boolean powered(int i) { return (power&(1<<i))!=0; }
    public void replaceInput(int i,int n) { log.append('i').append(i).append(':').append(n); a[i]=n; }
    public void replaceOutput(int i,int n) { log.append('o').append(i).append(':').append(n); b[i]=n; }
    public void swapReserve(int i,boolean full) {
        require(b[i]==(full?0:64) && reserve[i]==(full?64:0));
        log.append('s').append(i);
        reserve[i]=b[i];
        b[i]=64-b[i];
        swaps++;
    }
    public void install(World w) {}
    public void endTick(World w,long t) {}
    public int beforeMask() { return before; }
    public int afterMask() { return after; }
    private void view(Frame f,int i,boolean first) {
        saved=f;
        events++;
        log.append(first?'B':'F').append(i);
        for (int k=0;k<8;k++) {
            require(f.input(k)==a[k] && f.output(k)==b[k]);
            log.append('/').append(f.progress(k)).append(',').append(a[k]).append(',').append(b[k]);
        }
        int code=(i*19+turn*3+events*5)&31;
        int from=code<4?i:code&7;
        int to=(from+1+code%5)&7;
        if (code<19 && a[from]>0 && a[to]<64) {
            f.transfer(from,to);
            moves++;
            if (from<i || to<i) early++;
            if (from>i || to>i) later++;
        } else if (code>=19) {
            if (b[from]==0 && reserve[from]==64) f.block(from,true);
            else if (b[from]==64 && reserve[from]==0) f.block(from,false);
        }
    }
    public boolean before(Frame f,int i) {
        view(f,i,true);
        return ((f.output((i+7)%8)+f.progress((i+1)%8)+turn+i)&3)==0;
    }
    public void after(Frame f,int i) { view(f,i,false); }
    void expired() {
        if (saved==null) return;
        try { saved.input(0); throw new AssertionError("handle escaped"); }
        catch (IllegalStateException expected) {}
    }

    public static void main(String[] args) {
        int checks=0,events=0,moves=0,swaps=0,canceled=0,saves=0,earlier=0,later=0;
        for (int seed=0;seed<256;seed++) {
            var rng=new SplittableRandom(136+seed);
            int y=switch(seed) { case 0 -> 0; case 255 -> 255; default -> rng.nextInt(256); };
            Exercise l=new Exercise(seed,y),r=new Exercise(seed,y);
            long initial=0;
            for (int i=0;i<8;i++) initial|=(long)rng.nextInt(9)<<(4*i);
            Matrix p=new Matrix(l,'P',initial),c=new Matrix(r,'C',initial);
            for (int t=0;t<256;t++) {
                l.log.setLength(0);
                r.log.setLength(0);
                l.turn=r.turn=t;
                l.power=r.power=rng.nextInt(256);
                for (int i=0;i<8;i++) {
                    if (t==0 || rng.nextInt(12)==0) l.a[i]=r.a[i]=rng.nextInt(9);
                    if (t==0 || rng.nextInt(13)==0) {
                        l.b[i]=r.b[i]=rng.nextBoolean()?0:rng.nextInt(60,65);
                        l.reserve[i]=r.reserve[i]=64;
                    }
                }
                int mass=Arrays.stream(l.a).sum()+Arrays.stream(l.b).sum()+Arrays.stream(l.reserve).sum();
                p.tick(l);
                c.tick(r);
                require(l.log.toString().equals(r.log.toString()) && p.save()==c.save());
                require(Arrays.equals(l.a,r.a) && Arrays.equals(l.b,r.b) && Arrays.equals(l.reserve,r.reserve));
                require(mass==Arrays.stream(r.a).sum()+Arrays.stream(r.b).sum()+Arrays.stream(r.reserve).sum());
                require(p.canceled==c.canceled && p.made==c.made);
                l.expired();
                r.expired();
                checks+=8;
                canceled+=Integer.bitCount(p.canceled);
                if (t%7==0) {
                    c=new Matrix(r,'C',c.save());
                    saves++;
                }
            }
            events+=r.events;
            moves+=r.moves;
            swaps+=r.swaps;
            earlier+=r.early;
            later+=r.later;
        }
        require(earlier>0 && later>0 && swaps>0 && canceled>0);
        System.out.printf("lanes=%d events=%d transfers=%d reserve=%d earlier=%d later=%d canceled=%d saves=%d%n",
                          checks,events,moves,swaps,earlier,later,canceled,saves);
    }
}
