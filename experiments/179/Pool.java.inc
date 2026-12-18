// Check the exact zlib stream against the immutable mailbox snapshot on a worker.
    // The IOWorker independently checks the current serialized tag just before writing.
    private static boolean checkFrame(Slot slot,int size) throws IOException {
        long start=System.nanoTime();
        try (var input=new java.util.zip.InflaterInputStream(
                new ByteArrayInputStream(slot.out.data,5,slot.out.n-5))) {
            int pos=0;
            for (int k;(k=input.read(slot.scratch))!=-1;pos+=k) {
                if (k>size-pos || !Arrays.equals(slot.scratch,0,k,slot.raw.data,pos,pos+k)) return false;
            }
            return pos==size;
        } finally {
            verifyNs.addAndGet(System.nanoTime()-start);
        }
    }

    static final AtomicLong verifyNs=new AtomicLong();
    static long initNs;

    static void open(boolean workers) {
        long start=System.nanoTime();
        if (workers) {
            for (int i=0;i<LIMIT;i++) free.add(new Slot());
            reset(2);
        }
        initNs=System.nanoTime()-start;
    }

    static void drain() {
        long start=System.nanoTime();
        while (!active.isEmpty() || enabled && free.size()!=LIMIT) {
            if (System.nanoTime()-start>30000000000L) throw new AssertionError("undrained compression");
            java.util.concurrent.locks.LockSupport.parkNanos(100000L);
        }
    }

    static void emit() {
        drain();
        StringBuilder row=new StringBuilder("PREP179 "+(enabled?4:0)+","+initNs);
        for(var v:counters) row.append(",").append(v.get());
        row.append(",").append(verifyNs.get()).append(",").append(usage(true)-startCpu)
            .append(",").append(usage(false)-startAlloc);
        System.out.println(row);
        enabled=false;
    }
}
