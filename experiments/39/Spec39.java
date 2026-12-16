import java.io.*;
import java.nio.*;
import java.util.*;
import java.util.zip.CRC32;

/** One producer, one bounded speculative compressor. Only receives already committed versions. */
final class Spec39 implements AutoCloseable {
    static final int LIMIT=16<<20, JOBS=64, SLOTS=256;
    static final int REFUSED=1,CANCELLED=2,STALE=3,HIT=4,BAD=5,FAILED=6;
    static final class Job {
        final int slot,version,offered;
        byte[] input;
        ByteBuffer packed;
        long checksum,begin,end;
        int reserved,outcome;
        Job(int slot,int version,int offered) {
            this.slot=slot; this.version=version; this.offered=offered;
        }
    }

    interface Packer { ByteBuffer pack(byte[] raw) throws IOException; }
    final Packer packer;
    final int policy,limit;
    final Thread worker;
    final ArrayDeque<Job> queue=new ArrayDeque<>();
    final Job[] live=new Job[1024];
    final int[] seen=new int[1024];
    final BitSet quiet=new BitSet(1024);
    // Measurement ledger only. Released entries retain no input or compressed arrays.
    final ArrayList<Job> events=new ArrayList<>(480);
    int retained,entries,highBytes,highEntries,highJobs;
    long workerCpu,workerAlloc,workerHeap;
    Job running;
    boolean sealed;
    Throwable error;

    Spec39(int policy,int limit,Packer packer) {
        this.policy=policy;
        this.limit=limit;
        this.packer=packer;
        worker=policy==0?null:new Thread(this::run,"chronon-39-pack");
        if (worker!=null) worker.start();
    }

    int jobs() { return queue.size()+(running==null?0:1); }

    private void release(Job job,int result) {
        if (live[job.slot]==job) live[job.slot]=null;
        entries--;
        retained-=job.reserved;
        job.outcome=result;
        job.input=null;
        job.packed=null;
    }

    private void invalidate(int slot) {
        Job old=live[slot];
        if (old==null) return;
        live[slot]=null;
        if (old!=running) {
            if (old.packed==null && !queue.remove(old)) throw new AssertionError("lost job");
            release(old,old.packed==null?CANCELLED:STALE);
        }
    }

    private void offer(int slot,int now,byte[] raw) {
        var job=new Job(slot,seen[slot],now);
        events.add(job);
        int need=raw.length*2+512;
        if (jobs()>=JOBS || entries>=SLOTS || need>limit-retained) {
            job.outcome=REFUSED;
            return;
        }
        if (live[slot]!=null) throw new AssertionError("duplicate");
        live[slot]=job;
        job.input=raw;
        job.reserved=need;
        retained+=need;
        entries++;
        queue.addLast(job);
        highEntries=Math.max(highEntries,entries);
        highJobs=Math.max(highJobs,jobs());
        highBytes=Math.max(highBytes,retained);
    }

    // A quiet batch is observed, never predicted. Version numbers are one-based.
    synchronized int commit(int t,Wal37.Edit[] edits,byte[][] latest) {
        if (sealed) throw new IllegalStateException("closed");
        if (policy==0) return 0;
        for (var e:edits) {
            invalidate(e.slot());
            quiet.clear(e.slot());
        }
        for (int k=quiet.nextSetBit(0);k>=0;k=quiet.nextSetBit(k+1)) offer(k,t,latest[k]);
        quiet.clear();
        for (var e:edits) {
            int k=e.slot(),prior=seen[k];
            seen[k]=t;
            if (policy==1 || (policy==3 && prior>0 && t-prior>1)) offer(k,t,e.raw());
            else if (policy==2 || (policy==3 && prior>0)) quiet.set(k);
        }
        notifyAll();
        return jobs();
    }

    static long crc(ByteBuffer buf) {
        var crc=new CRC32();
        crc.update(buf.duplicate());
        return crc.getValue();
    }

    private void run() {
        long c=Release34.cpu(),a=Release34.alloc();
        try {
            while (true) {
                Job job;
                synchronized (this) {
                    while (queue.isEmpty() && !sealed) wait();
                    if (queue.isEmpty()) return;
                    running=job=queue.removeFirst();
                }
                job.begin=Sync32.now();
                ByteBuffer packed=null;
                try {
                    packed=packer.pack(job.input);
                    job.checksum=crc(packed);
                } catch (IOException failed) {
                    packed=null; // The authoritative WAL remains available for serial export.
                }
                job.end=Sync32.now();
                synchronized (this) {
                    running=null;
                    if (packed==null || packed.capacity()+job.input.length>job.reserved) release(job,FAILED);
                    else if (live[job.slot]!=job) release(job,STALE);
                    else {
                        retained-=job.reserved;
                        job.packed=packed;
                        job.reserved=job.input.length+packed.capacity();
                        retained+=job.reserved;
                    }
                }
                workerHeap=Math.max(workerHeap,Duet33.heap());
            }
        } catch (Throwable failure) {
            error=failure;
        } finally {
            workerCpu=Release34.cpu()-c;
            workerAlloc=Release34.alloc()-a;
        }
    }

    synchronized void seal() {
        sealed=true;
        notifyAll();
    }

    public void close() throws InterruptedException {
        seal();
        if (worker!=null) worker.join();
        if (error!=null) throw new IllegalStateException("worker failed",error);
        if (jobs()!=0) throw new AssertionError("unpaid work");
    }

    ByteBuffer take(Wal37.Edit e,int version) {
        if (!sealed || (worker!=null && worker.isAlive())) throw new IllegalStateException("not drained");
        var job=live[e.slot()];
        if (job==null) return null;
        var buf=job.packed;
        boolean ok=job.slot==e.slot() && job.version==version && Arrays.equals(e.raw(),job.input)
                   && job.checksum==crc(buf);
        release(job,ok?HIT:BAD);
        return ok?buf:null;
    }
}
