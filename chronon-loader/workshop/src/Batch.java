package chronon.live;

import java.util.*;

/**
 * A closed native recipe. A cohort starts with an eight-tick hold. Later disturbances are local.
 * Time is global. A line's accepted age is clamp(time - delay, 0, end).
 * The selected line is stored separately so it never invalidates the cold snapshot.
 */
final class Batch {
    static final int LIMIT=1_000_000;
    private static final int MAGIC=0x43483301;
    record Balance(int reserve,int supply,int hopper,int press,int ready,int sent) {}
    record Card(int delay,int sent) {}
    // Immutable once handed to command storage. Neither array is exposed to providers.
    record Image(int[] head,int[] other,int[] mask) {}
    private static final Card LATE=new Card(8,0);
    private final BitSet group;
    private final int[] membership;
    private final int groupSize,signature;
    private static final Card ZERO=new Card(0,0);
    private final TreeMap<Integer,Card> cold=new TreeMap<>();
    private int[] encoded;
    private int checksum;
    private Card hot=ZERO;
    private final boolean scan;
    private int selected;
    private long time;
    private int made,issued;
    final int n,stacks,end,limit;
    private final int[] due=new int[8];
    private final TreeMap<Long,Integer> edges=new TreeMap<>();

    Batch(int n,int stacks,boolean scan) {
        this(n,stacks,scan,new BitSet());
    }

    Batch(int n,int stacks,boolean scan,BitSet eight) {
        if (n<1 || n>LIMIT || stacks<1 || stacks>24) throw new IllegalArgumentException("size");
        this.n=n;
        this.stacks=stacks;
        this.scan=scan;
        end=512*stacks+9;
        limit=64*stacks;
        require(eight.length()<=n);
        group=(BitSet)eight.clone();
        groupSize=group.cardinality();
        membership=pack(group);
        signature=Arrays.hashCode(membership);
        hot=initial(0);
        schedule(0,n-groupSize);
        schedule(8,groupSize);
    }

    // Sorted half-open runs or a dense bit mask, whichever has fewer int words.
    private static int[] pack(BitSet bits) {
        if (bits.isEmpty()) return new int[0];
        int words=(bits.length()+31)/32;
        int[] a=new int[1+words];
        int k=1;
        for(int i=bits.nextSetBit(0);i>=0;i=bits.nextSetBit(bits.nextClearBit(i))) {
            if (k+2>a.length) {
                Arrays.fill(a,0);
                a[0]=1;
                for(int j=bits.nextSetBit(0);j>=0;j=bits.nextSetBit(j+1))
                    a[1+j/32]|=1<<(j%32);
                return a;
            }
            a[k++]=i;
            a[k++]=bits.nextClearBit(i);
        }
        return Arrays.copyOf(a,k);
    }

    private static BitSet unpack(int[] mask) {
        var bits=new BitSet();
        if (mask.length==0) return bits;
        require(mask.length<=1+(LIMIT+31)/32);
        if (mask[0]==0) {
            require(mask.length%2==1);
            for (int i=1;i<mask.length;i+=2) {
                require(mask[i]>=0 && mask[i]<mask[i+1] && mask[i+1]<=LIMIT);
                bits.set(mask[i],mask[i+1]);
            }
        } else {
            require(mask[0]==1);
            for(int i=1;i<mask.length;i++)
                for(int x=mask[i];x!=0;x&=x-1) bits.set(32*(i-1)+Integer.numberOfTrailingZeros(x));
        }
        return bits;
    }
    private static void require(boolean ok) {
        if (!ok) throw new IllegalArgumentException("inconsistent production ledger");
    }
    private int age(Card c) { return (int)Math.clamp(time-c.delay,0,end); }
    private int bounded(int x) { return Math.clamp(x,0,limit); }
    private int units(Card c) { return bounded(((age(c)+7)>>>3)-2); }
    private Card initial(int id) { return group.get(id)?LATE:ZERO; }
    private Card card(int id) {
        Objects.checkIndex(id,n);
        return id==selected?hot:cold.getOrDefault(id,initial(id));
    }
    int age(int id) { return age(card(id)); }
    int selected() { return selected; }
    int changed() { return cold.size()+(hot.equals(initial(selected))?0:1); }
    int made() { return made; }
    int sent() { return issued; }
    long time() { return time; }
    boolean complete() { return made==n*limit; }
    int available() { return units(hot)-hot.sent; }
    String mode() { return scan?"scan":"pulse"; }

    Balance balance(int id) {
        var c=card(id);
        int a=age(c),cycles=(a+7)>>>3;
        int loaded=64*Math.min(stacks,1+Math.max(0,a-1)/512);
        int pulled=bounded(cycles),pushed=bounded(cycles-1),out=units(c);
        return new Balance(limit-loaded,loaded-pulled,pulled-pushed,pushed-out,out-c.sent,c.sent);
    }

    void select(int id) {
        Objects.checkIndex(id,n);
        if (id==selected) return;
        if (!hot.equals(initial(selected))) { cold.put(selected,hot); encoded=null; }
        selected=id;
        var next=cold.remove(id);
        if (next!=null) encoded=null;
        hot=next==null?initial(id):next;
    }

    // Each line publishes on one residue modulo 8 from delay+17 to delay+end inclusive.
    // Pair signed edges with a ring of active counts. Retroactive edges adjust the ring.
    private void edge(long k,int delta) {
        if (k<=time) due[(int)(k&7)]+=delta;
        else edges.merge(k,delta,(a,b)->a+b==0?null:a+b);
    }
    private void schedule(int delay,int count) {
        if (scan || count==0) return;
        edge(delay+17L,count);
        edge(delay+end+8L,-count);
    }
    private int count() {
        int total=(n-groupSize)*units(ZERO);
        for (int i=group.nextSetBit(0);i>=0;i=group.nextSetBit(i+1))
            total+=units(initial(i));
        total+=units(hot)-units(initial(selected));
        for (var e:cold.entrySet()) total+=units(e.getValue())-units(initial(e.getKey()));
        return total;
    }
    int advance(boolean hold) {
        if (complete()) return 0;
        int alreadyPaid=0;
        if (hold && hot.delay<=time && age(hot)<end) {
            // Moving the residue one tick forward also moves a just-paid pulse.
            // It remains in the ring for subsequent cycles, but must not fire twice.
            if (age(hot)>=17 && (age(hot)-17)%8==0) alreadyPaid=1;
            int delay=Math.incrementExact(hot.delay);
            schedule(hot.delay,-1);
            schedule(delay,1);
            hot=new Card(delay,hot.sent);
        }
        int before=made;
        time++;
        if (scan) made=count();
        else {
            int slot=(int)(time&7);
            if (!edges.isEmpty() && edges.firstKey()==time) due[slot]+=edges.pollFirstEntry().getValue();
            made+=due[slot]-alreadyPaid;
        }
        require(made>=before && made-before<=n && made<=n*limit);
        return made-before;
    }

    // Invoked once after the server accepts a stack unit. No deferred offers or borrowed slots.
    void sentOne() {
        require(available()>0);
        hot=new Card(hot.delay,hot.sent+1);
        issued++;
    }

    Image image() {
        if (scan || encoded==null) {
            int[] values=new int[cold.size()*3];
            int pos=0;
            for (var e:cold.entrySet()) {
                values[pos++]=e.getKey();
                values[pos++]=e.getValue().delay;
                values[pos++]=e.getValue().sent;
            }
            encoded=values;
            checksum=Arrays.hashCode(values);
        }
        int[] head={MAGIC,n,stacks,Math.toIntExact(time),selected,hot.delay,hot.sent,made,issued,checksum,signature};
        return new Image(head,encoded,membership);
    }

    static Batch restore(Image image,boolean scan) {
        int[] h=image.head,v=image.other;
        require(h.length==11 && h[0]==MAGIC && h[3]>=0 && v.length%3==0 && h[9]==Arrays.hashCode(v));
        Batch b=new Batch(h[1],h[2],scan,unpack(image.mask));
        require(b.signature==h[10] && Arrays.equals(image.mask,b.membership));
        b.time=h[3];
        b.edges.clear();
        b.schedule(0,b.n-b.groupSize);
        b.schedule(8,b.groupSize);
        b.selected=Objects.checkIndex(h[4],b.n);
        b.hot=new Card(h[5],h[6]);
        b.validate(b.selected,b.hot);
        int last=-1,maxDelay=Math.max(b.hot.delay,b.groupSize>0?8:0);
        for(int k=0;k<v.length;k+=3) {
            int id=v[k];
            var c=new Card(v[k+1],v[k+2]);
            require(id>last && id<b.n && id!=b.selected && !c.equals(b.initial(id)));
            b.validate(id,c);
            b.cold.put(id,c);
            maxDelay=Math.max(c.delay,maxDelay);
            last=id;
        }
        b.made=b.count();
        require(b.time<=maxDelay+(long)b.end && b.made==h[7] && b.issued==h[8]);
        return b;
    }

    private void validate(int id,Card c) {
        require(c.delay>=initial(id).delay && c.delay<=Math.max(time,initial(id).delay) && c.sent>=0 && c.sent<=units(c));
        issued=Math.addExact(issued,c.sent);
        schedule(initial(id).delay,-1);
        schedule(c.delay,1);
    }
}
