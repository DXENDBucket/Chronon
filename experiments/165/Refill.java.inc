// A single owner can continue using a logical source count even when it is zero.
// Until release, a raw slot is a read cache. A recipient may not retain or mutate it.
    private static boolean owned,loading;
    private static int generation,front;
    private static int[] stamp;
    static int offers,marks,created,cleared,probes,logical;
    static long inputNs,scanNs,dispatchNs,inputBytes;

    static void reset165() {
        offers=marks=created=cleared=probes=logical=0;
        inputNs=scanNs=dispatchNs=inputBytes=0;
    }

    private static int available(int i) {
        if (loading) return i<front?64:0;
        return stock-(running && i<Phase103.next?1:0);
    }

    private static void load(Tracked56 s,int i) {
        int n=available(i);
        check(n>=0 && n<=64,"commit frontier");
        var raw=s.get(0);
        if (n==0) {
            if (raw!=ItemStack.EMPTY) {
                check(plain(raw),"unexpected components");
                s.set(0,ItemStack.EMPTY);
                cleared++;
            }
        } else if (stamp!=null && stamp[i]!=generation) {
            s.set(0,new ItemStack(Items.COBBLESTONE,n));
            stamp[i]=generation;
            created++;
        } else {
            check(plain(raw),"not a plain source");
            raw.setCount(n);
        }
        reads++;
    }

    private static void mark(int i) {
        Fuse97.mark(in[i].getLevel(),in[i].getBlockPos());
        marks++;
    }

    private static void offer(int i,ItemStack item) {
        check(loading && i==front && i<live && available(i)==0
                && item.getCount()==64 && plain(item),"unrepresentable input");
        if (i<32*DEPTH149 && (i&7)==0 && (i/32)%8==0) mark(i);
        front++;
    }

    static void refill() {
        long start=TIMED165?System.nanoTime():0;
        long base=TIMED165?bean.getCurrentThreadAllocatedBytes():0;
        if (SHARED165) {
            check(Epoch67.live() && Sink141.active() && owned && !running && !loading
                  && stock==0 && live==N,"invalid refill");
            front=0;
            generation=Math.incrementExact(generation);
            loading=true;
        }
        if (ARM165=='C') {
            // Private input with no callbacks until the whole range has been supplied.
            for (int z=0;z<DEPTH149;z+=8) for (int x=0;x<32;x+=8) mark(z*32+x);
            front=live;
            added=Math.multiplyExact(64,live);
            offers++;
        } else {
            for (int i=0;i<N;i++) if (selected(i)) {
                if (ARM165=='E') offer(i,new ItemStack(Items.COBBLESTONE,64));
                else {
                    check(in[i].isEmpty(),"input occupied");
                    in[i].setItem(0,new ItemStack(Items.COBBLESTONE,64));
                    if (SHARED165) front++;
                }
                added+=64;
                offers++;
                if (CAPTURE149 && i==live/2) witness(i,true);
            }
        }
        if (SHARED165) {
            check(front==live,"partial refill");
            stock=64;
            loading=false;
        }
        if (CAPTURE149) witness(live/2,false);
        if (TIMED165) {
            inputBytes=bean.getCurrentThreadAllocatedBytes()-base;
            inputNs=System.nanoTime()-start;
        }
    }

    static void witness(int i,boolean partial) {
        for (int j=i-1;j<=i+1;j++) {
            int want=partial && j>i?0:64;
            check(in[j].getItem(0).getCount()==want && in[j].isEmpty()==(want==0),"input observation");
            Series149.cuts.put("supply_"+(partial?1:0)+"_"+(j-i),
                 in[j].saveWithoutMetadata(in[j].getLevel().registryAccess()));
            probes++;
        }
    }
