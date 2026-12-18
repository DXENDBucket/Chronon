package chronon.live;

import java.util.*;

/**
 * Closed native recipe. The only per-line disturbance is a hold sampled before the
 * transition. No listener, world inventory, borrowed stack or hidden deferred result.
 * The state of a line is exactly its number of accepted clocks, including the initial pull.
 */
public final class Fleet {
    public record Counts(int reserve,int supply,int hopper,int press,int product) {}
    private static final int MAGIC=0x43483201;
    public static final int LIMIT=1_000_000;
    public final int n,stacks,end;
    private final TreeMap<Integer,Integer> exceptions=new TreeMap<>();
    private final int[] scalar;
    private int base,selected;
    private long made;

    public Fleet(int size,int depth,boolean reference) {
        if (size<1 || size>LIMIT || depth<1 || depth>24) throw new IllegalArgumentException("dimensions");
        n=size;
        stacks=depth;
        end=512*depth+9;
        scalar=reference?new int[n]:null;
    }

    public int common() { return base; }
    public int selected() { return selected; }
    public int exceptions() { return exceptions.size(); }
    public boolean complete() { return base==end && exceptions.isEmpty(); }
    public long products() { return made; }
    public String mode() { return scalar==null?"shared":"scalar"; }
    public void select(int id) { selected=Objects.checkIndex(id,n); }
    public int elapsed(int id) {
        Objects.checkIndex(id,n);
        return scalar==null?exceptions.getOrDefault(id,base):scalar[id];
    }

    private int bounded(int x) { return Math.clamp(x,0,64*stacks); }
    private int output(int age) { return bounded(((age+7)>>>3)-2); }
    public Counts state(int id) {
        int age=elapsed(id);
        int cycles=(age+7)>>>3;
        int loaded=64*Math.min(stacks,1+Math.max(0,age-1)/512);
        int pulled=bounded(cycles),pushed=bounded(cycles-1),made=output(age);
        return new Counts(64*stacks-loaded,loaded-pulled,pulled-pushed,pushed-made,made);
    }

    /** One synchronous transition. A held line retains its exact previous phase. */
    public long advance(boolean hold) {
        if (complete()) return 0;
        long was=made;
        int exempt=hold?selected:-1;
        int next=Math.min(end,base+1);
        if (scalar!=null) {
            long sum=0;
            for (int i=0;i<n;i++) {
                if (i!=exempt && scalar[i]<end) scalar[i]++;
                sum+=output(scalar[i]);
            }
            made=sum;
        }
        if (hold && base<end) exceptions.putIfAbsent(selected,base);
        long projected=(long)(n-exceptions.size())*output(next);
        if (!exceptions.isEmpty()) {
            var it=exceptions.entrySet().iterator();
            while (it.hasNext()) {
                var e=it.next();
                int t=e.getValue()+(e.getKey()==exempt?0:1);
                projected+=output(t);
                if (t==next) it.remove();
                else e.setValue(t);
            }
        }
        base=next;
        if (scalar==null) made=projected;
        if (made!=projected || made<was || made-was>n) throw new IllegalStateException("projection");
        return made-was;
    }

    /** Write the entire current state, not an event queue or a simulation to replay. */
    public int[] snapshot() {
        int[] out=new int[6+exceptions.size()*2];
        out[0]=MAGIC; out[1]=n; out[2]=stacks; out[3]=base; out[4]=selected;
        int k=6;
        for(var e:exceptions.entrySet()) {
            out[k++]=e.getKey();
            out[k++]=e.getValue();
        }
        out[5]=Math.toIntExact(made);
        return out;
    }

    public static Fleet restore(int[] data,boolean reference) {
        if (data.length<6 || (data.length&1)!=0 || data[0]!=MAGIC) throw new IllegalArgumentException("schema");
        Fleet f=new Fleet(data[1],data[2],reference);
        int base=f.base=data[3];
        if (base<0 || base>f.end || data[4]<0 || data[4]>=f.n) throw new IllegalArgumentException("phase");
        f.select(data[4]);
        if (f.scalar!=null) Arrays.fill(f.scalar,base);
        f.made=(long)f.output(base)*f.n;
        int last=-1;
        for(int k=6;k<data.length;k+=2) {
            int i=data[k],age=data[k+1];
            if (i<=last || i>=f.n || age<0 || age>=base) throw new IllegalArgumentException("exception");
            f.exceptions.put(i,age);
            if (f.scalar!=null) f.scalar[i]=age;
            f.made+=f.output(age)-f.output(base);
            last=i;
        }
        if (f.made!=data[5]) throw new IllegalArgumentException("mass");
        return f;
    }
}
