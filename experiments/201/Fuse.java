import chronon.fuse.Plan;
import com.sun.management.ThreadMXBean;
import java.io.BufferedWriter;
import java.lang.management.ManagementFactory;
import java.nio.file.*;
import java.util.Arrays;

/**
 * Reuse the unmodified 193 owner, including its real checkpoint codec. No server CSV is an input.
 * Only the inter-reader operations and consumers come from the linked declarations.
 */
public final class Fuse {
    static final int BLOCK=128,END=1024,CUT=512,WARMUPS=2;
    static final int[] READERS={1,64,1024,2048,4096,6144,8192,8192};

    static final class Event {
        final Owner.Row row=new Owner.Row();
        final long[] prefix=new long[18];
        long folds,visits,verify;
        int callbacks,refreshes,crc;

        // Only viewer 1 receives the temporary transfer. Check every repeat before encoding it.
        void collect(Plan plan) {
            Owner.require(plan.callbacks==row.subscribers);
            visits=plan.visits;
            folds=plan.folds;
            callbacks=plan.callbacks;
            refreshes=plan.refreshes;
            for (int v=0;v<callbacks;v++) {
                long value=plan.result(v);
                if (v<prefix.length) prefix[v]=value;
                else Owner.require(value==prefix[2+(v-2)%16]);
            }
        }
    }

    static final class Bridge implements Plan.Source {
        final Owner.World world;
        final Plan plan;
        final int[] pending=new int[Owner.N],before=new int[Owner.N];
        Owner.Row row;
        boolean opaque;

        Bridge(Plan p,Owner.World w) {
            plan=p;
            world=w;
            plan.revoke();
        }
        @Override public int total(int i) { return world.bank.count(i,row); }
        @Override public void relay(boolean undo) {
            long start=System.nanoTime();
            Owner.require(row.edits==(undo?2:0));
            world.relay(opaque?7:3,undo?2:1,row);
            if (!opaque) {
                plan.changed(0,undo?1:-1);
                plan.changed(1,undo?-1:1);
            }
            row.move+=System.nanoTime()-start;
        }
        void pulse() {
            // Do not predict a release from the input schedule. Check every actual debit and credit.
            int n=0;
            for (int i=0;i<Owner.N;i++) if (world.waiting[i]!=0) {
                pending[n]=i;
                before[n]=world.bank.get(i,0);
                n++;
            }
            world.pulse(row);
            Owner.require(n==row.sent);
            for (int k=0;k<n;k++) {
                Owner.require(world.bank.get(pending[k],0)==before[k]+1);
                plan.changed(pending[k],1);
            }
        }
        void tick(int t,Event e) {
            row=e.row;
            row.step=t+1;
            if (t%8==0) {
                pulse();
                e.crc=world.checksum;
            }
            row.subscribers=READERS[t/BLOCK];
            opaque=t>=7*BLOCK;
            long a=System.nanoTime();
            plan.inspect(row.subscribers,opaque,this);
            long b=System.nanoTime();
            row.view=b-a-row.move;
            row.answer=plan.answer;
            row.intermediate=plan.intermediate;
            e.collect(plan);
            e.verify=System.nanoTime()-b;
            row.wave=world.wave;
            row.production=world.production;
            row.admitted=world.admitted;
            row.delivered=world.delivered;
            row.work=row.records=world.work;
            row.checksum=world.checksum;
            row.expanded=world.bank.expanded;
            row.storage=world.bank.storage();
        }
    }

    static final class Run {
        final Event[] ticks=new Event[END];
        final long[] cpu=new long[READERS.length],alloc=cpu.clone(),heap=cpu.clone(),freeze=cpu.clone();
        final int first;
        final long setup;
        byte[] pendingCut,finalCut;
        Run(Plan plan,byte[] saved) {
            for (int i=0;i<END;i++) ticks[i]=new Event();
            var bean=(ThreadMXBean)ManagementFactory.getThreadMXBean();
            Owner.require(bean.isThreadCpuTimeEnabled() && bean.isThreadAllocatedMemoryEnabled());
            var rt=Runtime.getRuntime();
            long start=System.nanoTime();
            var w=new Owner.World(true);
            first=saved==null?0:w.restore(saved);
            Owner.require(saved==null || first==CUT);
            var bridge=new Bridge(plan,w);
            setup=System.nanoTime()-start;
            for (int s=first/BLOCK;s<READERS.length;s++) {
                long c=bean.getCurrentThreadCpuTime(),b=bean.getCurrentThreadAllocatedBytes();
                for (int t=s*BLOCK;t<(s+1)*BLOCK;t++) {
                    long a=System.nanoTime();
                    bridge.tick(t,ticks[t]);
                    Owner.Row r=ticks[t].row;
                    r.wall=System.nanoTime()-a;
                    r.begin=a-start;
                }
                cpu[s]=bean.getCurrentThreadCpuTime()-c;
                alloc[s]=bean.getCurrentThreadAllocatedBytes()-b;
                heap[s]=rt.totalMemory()-rt.freeMemory();
                int step=(s+1)*BLOCK;
                if (step==CUT || step==END) {
                    long a=System.nanoTime();
                    byte[] body=w.freeze(step);
                    freeze[s]=System.nanoTime()-a;
                    if (step==CUT) pendingCut=body; else finalCut=body;
                }
            }
            Owner.require(w.production==128L*Owner.LINES && w.admitted==130048 && w.admitted==w.delivered && w.work==0);
        }

        void save(Path dir,Plan plan,long load) throws Exception {
            Files.writeString(dir.resolve("plan.txt"),plan.describe());
            if (pendingCut!=null) Files.write(dir.resolve("512.bin"),pendingCut);
            Files.write(dir.resolve("1024.bin"),finalCut);
            try (BufferedWriter out=Files.newBufferedWriter(dir.resolve("ticks.csv"))) {
                out.write(Owner.Row.HEADER+",crc,folds,visits,callbacks,refreshes,verify_ns");
                for (int i=0;i<18;i++) out.write(",v"+i);
                out.write("\n");
                for (int t=first;t<END;t++) {
                    Event e=ticks[t];
                    out.write(e.row.csv()+","+e.crc+","+e.folds+","+e.visits+","+e.callbacks+","
                        +e.refreshes+","+e.verify);
                    for (long v:e.prefix) out.write(","+v);
                    out.write("\n");
                }
            }
            try (BufferedWriter out=Files.newBufferedWriter(dir.resolve("cost.csv"))) {
                out.write("stage,cpu,alloc,heap,freeze,setup,load\n");
                for (int s=first/BLOCK;s<READERS.length;s++)
                    out.write(s+","+cpu[s]+","+alloc[s]+","+heap[s]+","+freeze[s]+","+setup+","+load+"\n");
            }
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length<3 || args.length>4) throw new IllegalArgumentException("Fuse modules L|J|D output [cut]");
        long t=System.nanoTime();
        Plan plan=Plan.load(Path.of(args[0]),args[1]);
        long load=System.nanoTime()-t;
        byte[] prior=args.length==4?Files.readAllBytes(Path.of(args[3])):null;
        byte[] target=null;
        if (prior==null) for (int r=0;r<WARMUPS;r++) {
            Run run=new Run(plan,null);
            if (target!=null) Owner.require(Arrays.equals(target,run.finalCut));
            target=run.finalCut;
        }
        Run measured=new Run(plan,prior);
        if (target!=null) Owner.require(Arrays.equals(target,measured.finalCut));
        measured.save(Files.createDirectory(Path.of(args[2])),plan,load);
    }
}
