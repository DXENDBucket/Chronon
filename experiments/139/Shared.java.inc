    private long last;
    private int step=-1;
    private final String policy=System.getProperty("policy");
    private Pair[] pair;
    private Object comparator;
    private Method signal,analog;

    void setup() {
        try {
            signal=method("getOutputSignal");
            analog=method("getRedstoneSignalFromContainer",type("Container"));
        } catch (ReflectiveOperationException e) { throw new IllegalStateException(e); }
        command("chronon_arm",()->{
            if (step!=-1 || !java.util.Set.of("P","C","U").contains(policy)) throw new IllegalStateException();
            step=Math.toIntExact(read("chronon:shared"));
            last=time();
            System.out.println("SH arm="+step+" policy="+policy+" time="+last);
        });
    }

    boolean begin(long now) {
        if (step==-1 || last==now) return false;
        if (last+1!=now || pair!=null) throw new IllegalStateException("tick");
        last=now;
        step++;
        comparator=call(entity,level,make(position,9,4,4));
        pair=new Pair[]{new Pair(0),new Pair(1)};
        Probe.active=this;
        System.out.println("SH tick="+step+" time="+now+" signal="+call(signal,comparator));
        return true;
    }

    void finish() {
        for (var p:pair) p.finish();
        Probe.active=null;
        pair=null;
        store("chronon:shared",step);
        System.out.println("SH done="+step+" signal="+call(signal,comparator));
    }

    void notice() {
        main();
        System.out.println("SH notice="+pair[0].physical(2)+" signal="+call(signal,comparator));
    }

    public Pair pair(int index) { main(); return pair[index]; }
    public int step() { main(); return step; }

    /** Fixed test layout. Slots 0/1 are the two inputs, 2 the shared receiver, 3 the drain. */
    public final class Pair {
        private final int index;
        private final Object[] barrels=new Object[4];
        private int word,published,writes;
        private java.util.function.Predicate<Pair> gate;
        private boolean inside;
        Pair(int index) {
            this.index=index;
            for (int i=0;i<4;i++) {
                barrels[i]=barrel(2+3*i,4,4+6*index);
                int n=physical(i);
                if (n<0 || n>64) throw new IllegalStateException("inventory");
                word|=n<<(8*i);
            }
            published=(word>>>16)&255;
        }
        private void check() {
            main();
            if (pair==null || pair[index]!=this) throw new IllegalStateException("expired");
        }
        private int physical(int i) { return count(barrels[i],i<2?cobble:stone); }
        public int value(int i) {
            check();
            if (i<0 || i>3) throw new IndexOutOfBoundsException();
            return (word>>>(i*8))&255;
        }
        private void replace(int i,int n) {
            call(write,barrels[i],0,make(stack,i<2?cobble:stone,n));
            call(dirty,barrels[i]);
            if (physical(i)!=n) throw new IllegalStateException("commit");
            System.out.println("SH write="+index+"/"+i+"/"+n);
        }
        private void publish() {
            int n=value(2);
            if (n==published) return;
            replace(2,n);
            published=n;
            writes++;
        }
        private void change(int i,int n) {
            if (n<0 || n>64) throw new IllegalStateException("count");
            word=(word&~(255<<(8*i))) | (n<<(8*i));
            if (i!=2) replace(i,n);
            else if (policy.equals("P") || (index==0 && policy.equals("C"))) publish();
        }
        public void watch(java.util.function.Predicate<Pair> listener) {
            check();
            if (inside) throw new IllegalStateException("reentry");
            gate=listener;
            System.out.println("SH watch="+index+"/"+(gate==null?0:1));
        }
        public int inspect() {
            check();
            publish();
            int n=physical(2);
            System.out.println("SH inspect="+index+"/"+n+"/"+call(analog,null,barrels[2]));
            return n;
        }
        public void drain() {
            int n=value(2),dest=value(3);
            if (dest+n>64 || n==0) throw new IllegalStateException("drain");
            change(2,0);
            change(3,dest+n);
            event("D");
        }
        public void press(int who) {
            check();
            if (inside || who<0 || who>1) throw new IllegalStateException("producer");
            if (gate!=null) {
                inside=true;
                boolean cancel;
                try { cancel=gate.test(this); }
                finally { inside=false; }
                if (cancel) { event("X"+who); return; }
            }
            if (value(who)==0 || value(2)>=64) { event("F"+who); return; }
            change(who,value(who)-1);
            change(2,value(2)+1);
            event("P"+who);
        }
        private void event(String op) {
            System.out.println("SH op="+index+"/"+op+"/"+value(0)+"/"+value(1)+"/"+value(2)+"/"+value(3));
        }
        private void finish() {
            publish();
            for (int i=0;i<4;i++) if (value(i)!=physical(i)) throw new IllegalStateException("stale slot");
            event("E"+writes);
        }
    }
