import chronon.fuse.Invalidation;
import chronon.fuse.Plan;
import com.sun.management.ThreadMXBean;
import java.io.BufferedWriter;
import java.lang.management.ManagementFactory;
import java.nio.file.*;
import java.util.Arrays;
import java.util.function.Consumer;

/** A fixed 204 replay, then independent suffixes restarted at 512 with extra synchronous commands. */
public final class Scope implements Invalidation.Host,Consumer<Invalidation.Handle> {
    static final int[] PAIRS={1,64,64,128,128,512,512,2048,4096,1};
    static final int[] STRIDE={1,1,64,1,32,1,8,1,1,1};
    static final int EXTRA=PAIRS.length, STAGES=8+EXTRA, BLOCK=128;
    static final class Sample {
        final Fuse.Event event=new Fuse.Event();
        long pages,touched,reads,revokes,proof,route;
    }
    static final class Cost {
        long cpu,alloc,heap,freeze,setup;
        int order;
    }

    final Plan plan;
    final Invalidation inv;
    final Owner.World world=new Owner.World(true);
    final int[] pending=new int[Owner.N],before=new int[Owner.N];
    Sample sample;
    Owner.Row r;
    int pairs,stride;
    boolean undo,raw;

    Scope(Plan p,String mode) {
        plan=p;
        inv=new Invalidation(p,this,mode);
    }

    public void invalidateAll() { Arrays.fill(world.bank.valid,false); }
    public int total(int i) { return inv.remember(i,world.bank.count(i,r)); }
    public int fresh(int i) {
        world.bank.valid[i]=false;
        return world.bank.count(i,r);
    }
    public void transfer(int from,int to) {
        var b=world.bank;
        int a=b.get(from,0),n=b.get(to,0);
        Owner.require(a>0 && a<=64 && n>=0 && n<64);
        b.set(from,0,a-1,r);
        b.set(to,0,n+1,r);
        Owner.require(b.get(from,0)==a-1 && b.get(to,0)==n+1);
        r.edits+=2;
        r.probes+=4;
        route(from,to);
    }

    void route(int from,int to) { sample.route=sample.route*1000003+((long)from<<16)+to; }
    public void accept(Invalidation.Handle handle) {
        for (int k=0;k<pairs;k++) {
            int from=2*stride*k;
            handle.transfer(from+(undo?1:0),from+(undo?0:1));
        }
    }
    public void relay(boolean reverse) {
        long a=System.nanoTime();
        undo=reverse;
        Owner.require(r.edits==(undo?pairs*2:0));
        if (raw) {
            world.relay(7,undo?2:1,r);
            route(undo?1:0,undo?0:1);
        } else inv.run(this);
        r.move+=System.nanoTime()-a;
    }

    void pulse() {
        int n=0;
        for (int i=0;i<Owner.N;i++) if (world.waiting[i]!=0) {
            pending[n]=i;
            before[n]=world.bank.get(i,0);
            n++;
        }
        world.pulse(r);
        Owner.require(n==r.sent);
        for (int k=0;k<n;k++) {
            Owner.require(world.bank.get(pending[k],0)==before[k]+1);
            inv.produced(pending[k]);
        }
    }

    void tick(int stage,int t,Sample s) {
        sample=s;
        r=s.event.row;
        r.step=t+1;
        if (t%8==0) {
            pulse();
            s.event.crc=world.checksum;
        }
        r.subscribers=stage<8?Fuse.READERS[stage]:8192;
        pairs=stage<8?1:PAIRS[stage-8];
        stride=stage<8?1:STRIDE[stage-8];
        raw=stage==7 || stage==STAGES-1;
        inv.pages=inv.touched=inv.rereads=inv.revokes=0;
        long a=System.nanoTime();
        plan.inspect(r.subscribers,raw,this);
        long b=System.nanoTime();
        r.view=b-a-r.move;
        r.answer=plan.answer;
        r.intermediate=plan.intermediate;
        s.event.collect(plan);
        long h=0;
        for (int v=0;v<plan.callbacks;v++) h=Long.rotateLeft(h,7)^plan.result(v);
        s.proof=h;
        s.event.verify=System.nanoTime()-b;
        r.wave=world.wave;
        r.production=world.production;
        r.admitted=world.admitted;
        r.delivered=world.delivered;
        r.work=r.records=world.work;
        r.checksum=world.checksum;
        r.expanded=world.bank.expanded;
        r.storage=world.bank.storage();
        s.pages=inv.pages;
        s.touched=inv.touched;
        s.reads=inv.rereads;
        s.revokes=inv.revokes;
    }

    static final class Run {
        final Cost[] costs=new Cost[STAGES];
        final Sample[] samples=new Sample[STAGES*BLOCK];
        byte[] cut,last,branch;
        Run(Plan plan,String job) {
            var bean=(ThreadMXBean)ManagementFactory.getThreadMXBean();
            Owner.require(bean.isThreadCpuTimeEnabled() && bean.isThreadAllocatedMemoryEnabled());
            for (int i=0;i<samples.length;i++) samples[i]=new Sample();
            var rt=Runtime.getRuntime();
            String mode=job.substring(1);
            long start=System.nanoTime();
            Scope s=null;
            for (int slot=0;slot<STAGES;slot++) {
                int j=slot-8;
                int stage=slot<8?slot:8+switch(job.charAt(0)) {
                    case '0' -> j;
                    case '1' -> EXTRA-j-1;
                    default -> (j*3+5)%EXTRA;
                };
                Cost c=costs[stage]=new Cost();
                c.order=slot;
                long t=System.nanoTime();
                if (slot==0 || slot>=8) {
                    s=new Scope(plan,mode);
                    if (slot>=8) Owner.require(s.world.restore(cut)==512);
                }
                c.setup=System.nanoTime()-t;
                long cpu=bean.getCurrentThreadCpuTime(),b=bean.getCurrentThreadAllocatedBytes();
                for (int z=0;z<BLOCK;z++) {
                    Sample event=samples[stage*BLOCK+z];
                    int step=(slot>=8?512:slot*BLOCK)+z;
                    long a=System.nanoTime();
                    s.tick(stage,step,event);
                    var row=event.event.row;
                    row.wall=System.nanoTime()-a;
                    row.begin=a-start;
                }
                c.cpu=bean.getCurrentThreadCpuTime()-cpu;
                c.alloc=bean.getCurrentThreadAllocatedBytes()-b;
                c.heap=rt.totalMemory()-rt.freeMemory();
                if (slot==3 || slot>=7) {
                    int step=slot==3?512:slot==7?1024:640;
                    long a=System.nanoTime();
                    byte[] bytes=s.world.freeze(step);
                    c.freeze=System.nanoTime()-a;
                    if (slot==3) cut=bytes;
                    else if (slot==7) last=bytes;
                    else if (branch==null) branch=bytes;
                    else Owner.require(Arrays.equals(branch,bytes));
                }
            }
        }

        void save(Path dir,Plan plan) throws Exception {
            Files.writeString(dir.resolve("plan.txt"),plan.describe());
            Files.write(dir.resolve("512.bin"),cut);
            Files.write(dir.resolve("640.bin"),branch);
            Files.write(dir.resolve("1024.bin"),last);
            try (BufferedWriter out=Files.newBufferedWriter(dir.resolve("ticks.csv"))) {
                out.write(Owner.Row.HEADER+",crc,folds,visits,callbacks,refreshes,verify_ns");
                for (int i=0;i<18;i++) out.write(",v"+i);
                out.write(",proof,route,pages,touched,reads,revokes\n");
                for (Sample s:samples) {
                    Fuse.Event e=s.event;
                    out.write(e.row.csv()+","+e.crc+","+e.folds+","+e.visits+","+e.callbacks+","+e.refreshes+","+
                              e.verify);
                    for (long v:e.prefix) out.write(","+v);
                    out.write(","+s.proof+","+s.route+","+s.pages+","+s.touched+","+s.reads+","+s.revokes+"\n");
                }
            }
            try (BufferedWriter out=Files.newBufferedWriter(dir.resolve("cost.csv"))) {
                out.write("stage,cpu,alloc,heap,freeze,setup,sequence\n");
                for (int i=0;i<STAGES;i++) {
                    Cost c=costs[i];
                    out.write(i+","+c.cpu+","+c.alloc+","+c.heap+","+c.freeze+","+c.setup+","+c.order+"\n");
                }
            }
        }
    }

    public static void main(String[] args) throws Exception {
        Plan plan=Plan.load(Path.of(args[0]),"D");
        byte[] last=null;
        for (int i=0;i<Fuse.WARMUPS;i++) {
            Run run=new Run(plan,args[1]);
            if (last!=null) Owner.require(Arrays.equals(last,run.last));
            last=run.last;
        }
        Run measured=new Run(plan,args[1]);
        Owner.require(Arrays.equals(last,measured.last));
        measured.save(Files.createDirectory(Path.of(args[1])),plan);
    }
}
