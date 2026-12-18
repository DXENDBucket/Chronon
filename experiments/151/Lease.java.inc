private final Object[][] bound=new Object[2][];
    private final int[] saved=new int[2];
    private int lookups,loads,rechecks,reads;
    private boolean lending;

    public final class Inputs {
        private final Pair owner;
        private boolean live=true;
        private Inputs(Pair p) { owner=p; }
        public boolean valid() { main(); return live; }
        private void require(int slot) {
            if (!valid() || slot<0 || slot>=2) throw new IllegalStateException("not a live input");
        }
        public int get(int slot) {
            require(slot);
            return owner.physical(slot);
        }
        public void set(int slot,int n) {
            require(slot);
            if (n<0 || n>64) throw new IllegalArgumentException("quantity");
            Object b=owner.barrels[slot];
            call(write,b,0,make(stack,cobble,n));
            call(dirty,b);
            System.out.println("SH native="+owner.index+"/"+slot+"/"+n);
        }
    }

    public void borrow(int group,java.util.function.Consumer<Inputs> operation) {
        main();
        if (lending || pair==null || target!=null) throw new IllegalStateException("nested loan");
        Pair p=pair[group];
        if (p.inside) throw new IllegalStateException("nested callback");
        Inputs slots=new Inputs(p);
        lending=true;
        try { operation.accept(slots); }
        finally {
            slots.live=false;
            lending=false;
        }
        // The operation knows exactly two inputs. It cannot read or mutate the shared output.
        int a=p.physical(0),b=p.physical(1);
        rechecks+=2;
        if (a<0 || a>64 || b<0 || b>64 || a+b!=p.value(0)+p.value(1))
            throw new IllegalStateException("illegal transfer");
        System.out.println("SH refresh="+group+"/"+p.value(0)+"/"+p.value(1)+"/"+a+"/"+b);
        p.word=(p.word&0xffff0000)|a|(b<<8);
    }
