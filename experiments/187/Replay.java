import com.sun.management.ThreadMXBean;
import java.io.BufferedWriter;
import java.lang.management.ManagementFactory;
import java.nio.ByteBuffer;
import java.nio.file.*;
import java.util.Arrays;
import java.util.zip.CRC32C;

/**
 * Closed host for the rotating foundry schedule. No game classes, reflection or input trace.
 * A slot is a byte because each side accepts one immutable item kind in this fixture.
 */
public final class Replay {
    static final int N=8192, M=27, PERIOD=8, STAGE=128, LINES=100_000_000;
    static final int CUT=1024, WARMUPS=3;
    static final int[] FAN={1,0,1,2,4,8,16,32, 0,1,2,2,2,32,32};
    static final int END=FAN.length*STAGE;

    enum Plan { S, I, F }  // Rescan once per write-free interval, incremental totals, terminal fold.
    static void require(boolean ok) { if (!ok) throw new IllegalStateException("inconsistent replay"); }

    static final class Row {
        static final String HEADER="step,wave,production,inserted,taken,sent,admitted,delivered,work,records,"
            +"checks,hash,subscribers,answer,queries,reads,writes,external,held,order,checksum,begin,wall,edit_ns";
        int step,wave,inserted,taken,sent,admitted,delivered,work,records,checks,subscribers;
        int queries,reads,writes,external,held,checksum;
        long production,hash,answer,order,begin,wall,edit;
        String csv() {
            return step+","+wave+","+production+","+inserted+","+taken+","+sent+","+admitted+","+delivered+","
                +work+","+records+","+checks+","+hash+","+subscribers+","+answer+","+queries+","+reads+","
                +writes+","+external+","+held+","+order+","+checksum+","+begin+","+wall+","+edit;
        }
    }

    static final class Host {
        final byte[] inputs=new byte[N*M], outputs=new byte[N*M];
        final byte[] ready=new byte[N], pending=new byte[N], hands=new byte[N];
        final int[] totals=new int[N];
        final Plan plan;
        final long[] weight,levels;
        long base,production;
        int wave,admitted,delivered,held,work;
        byte[] image;
        int checksum;

        Host(Plan plan) {
            this.plan=plan;
            weight=plan==Plan.F?new long[N]:null;
            levels=plan==Plan.F?new long[17]:null;
            if (weight!=null) {
                long w=1;
                for (int i=N-1;i>=0;i--) {
                    weight[i]=w;
                    w*=31;
                }
            }
        }

        // All writes to the output inventory go through this single-owner entry point.
        void update(int lane,int address,int delta,Row row) {
            int n=outputs[address]+delta;
            require(n>=0 && n<=64);
            outputs[address]=(byte)n;
            row.writes++;
            if (plan==Plan.S) return;
            int prev=totals[lane];
            totals[lane]=prev+delta;
            if (plan==Plan.F) {
                // A unit change crosses exactly one threshold, if it is in the tracked range.
                int crossing=Math.max(prev,prev+delta);
                long signed=weight[lane]*delta;
                base+=2*signed;
                if (crossing<=16) levels[crossing]+=signed;
            }
        }

        void inject(Row row) {
            if (wave>=127) return;  // One last pulse drains the press.
            for (int i=wave%PERIOD;i<N;i+=PERIOD) {
                int k=i*M+M-1;
                require(inputs[k]==0);
                inputs[k]=1;
                require(inputs[k]==1);
                row.inserted++;
                row.reads+=2;
            }
        }

        int send(int i,Row row) {
            if (ready[i]==0) return 0;
            for (int k=i*M;k<(i+1)*M;k++) {
                row.reads++;
                int n=outputs[k];
                if (n==64) continue;
                update(i,k,1,row);
                require(outputs[k]==n+1);
                row.reads++;
                ready[i]--;
                row.sent++;
                delivered++;
                return 1;
            }
            return -3;
        }

        int take(int i,Row row) {
            for (int k=i*M;k<(i+1)*M;k++) {
                row.reads++;
                int n=inputs[k];
                if (n==0) continue;
                inputs[k]--;
                require(inputs[k]==n-1 && pending[i]==0);
                row.reads++;
                pending[i]=1;
                work++;
                row.taken++;
                admitted++;
                return 1;
            }
            return 0;
        }

        // The same big-endian command array as Demo 4, frozen before the next wave.
        void publish(int records) {
            ByteBuffer b=ByteBuffer.allocate(4*(11+N+3*records));
            b.putInt(0x43480401).putInt(N).putInt(LINES).putInt(1).putInt(wave);
            b.putLong(admitted).putLong(delivered).putInt(records);
            for (int i=0;i<N;i++) b.putInt(i);
            for (int i=0;i<N;i++) {
                if (ready[i]+pending[i]>0)
                    b.putInt(i).putInt(ready[i]+pending[i]).putInt(pending[i]);
            }
            require(b.remaining()==4);
            CRC32C crc=new CRC32C();
            crc.update(b.array(),0,b.position());
            checksum=(int)crc.getValue();
            image=b.putInt(checksum).array();
        }

        void pulse(Row row) {
            inject(row);
            boolean changed=wave<128 || work!=0;
            if (wave<128) {
                wave++;
                production+=LINES;
            }
            for (int i=0;i<N;i++) {
                ready[i]+=pending[i];
                pending[i]=0;
            }
            work=0;
            int records=0;
            for (int i=0;i<N;i++) {
                int before=ready[i];
                int out=send(i,row), in=take(i,row);
                int left=ready[i], next=pending[i];
                require(left+next==before-(out==1?1:0)+in);
                if (left+next!=0) records++;
                row.hash=row.hash*1_000_003+(((i*31L+out)*31+in)*31+2*left+next);
                row.checks++;
            }
            // This closed schedule never blocks. A changed fixture must extend the contract.
            require(records==work && admitted-delivered==work);
            if (changed || row.sent+row.taken>0) publish(records);
        }

        void scan(Row row) {
            for (int i=0;i<N;i++) {
                int sum=0;
                for (int k=i*M;k<(i+1)*M;k++) sum+=outputs[k];
                totals[i]=sum;
            }
            row.queries+=N;
            row.reads+=N*M;
        }

        long observe(int threshold) {
            if (plan==Plan.F) return base+levels[threshold];
            long value=0;
            for (int n:totals) value=value*31+2*n+(n>=threshold?1:0);
            return value;
        }

        // The external actor owns a separate slot for every barrel. Never create or discard items.
        void edit(int stage,Row row) {
            int count=(stage==10 || stage==11)?N/8:N;
            int stride=stage==11?8:1;
            int rounds=stage==14?9:1;
            for (int r=0;r<rounds;r++) {
                for (int k=0;k<count;k++) {
                    int i=k*stride;
                    int delta=hands[i]==0?-1:1;
                    update(i,M*i,delta,row);
                    hands[i]-=delta;
                    held-=delta;
                    row.external++;
                    row.order=row.order*1_000_003+i*128L+outputs[M*i]*2+hands[i];
                }
            }
        }

        void tick(int t,Row row) {
            row.step=t+1;
            if (t%PERIOD==0) pulse(row);
            int stage=t/STAGE, fan=FAN[stage];
            int split=t<CUT?-1:(fan<2?0:1);
            boolean stale=true;
            for (int reader=0;reader<=fan;reader++) {
                if (reader==split) {
                    long start=System.nanoTime();
                    edit(stage,row);
                    row.edit=System.nanoTime()-start;
                    stale=true;
                }
                if (reader==fan) break;
                if (plan==Plan.S && stale) {
                    scan(row);
                    stale=false;
                }
                long answer=observe(1+reader%16);
                row.answer=row.answer*1_000_003+answer+reader;
            }
            row.wave=wave;
            row.production=production;
            row.admitted=admitted;
            row.delivered=delivered;
            row.work=row.records=work;
            row.held=held;
            row.subscribers=fan;
            row.checksum=checksum;
        }

        byte[] snapshot() {
            require(held==0 && work==0 && admitted==delivered && production==128L*LINES);
            return ByteBuffer.allocate(inputs.length+outputs.length+image.length)
                    .put(inputs).put(outputs).put(image).array();
        }
    }

    static final class Trace {
        final Row[] ticks=new Row[END];
        final long[] cpu=new long[FAN.length], bytes=cpu.clone(), heap=cpu.clone();
        byte[] cut;
        long setup;
        Trace(Plan plan) {
            for (int i=0;i<END;i++) ticks[i]=new Row();
            var bean=(ThreadMXBean)ManagementFactory.getThreadMXBean();
            require(bean.isThreadCpuTimeEnabled() && bean.isThreadAllocatedMemoryEnabled());
            var rt=Runtime.getRuntime();
            long start=System.nanoTime();
            Host h=new Host(plan);
            setup=System.nanoTime()-start;
            for (int s=0;s<FAN.length;s++) {
                long c=bean.getCurrentThreadCpuTime(), b=bean.getCurrentThreadAllocatedBytes();
                for (int t=s*STAGE;t<(s+1)*STAGE;t++) {
                    Row row=ticks[t];
                    long a=System.nanoTime();
                    h.tick(t,row);
                    row.wall=System.nanoTime()-a;
                    row.begin=a-start;
                }
                cpu[s]=bean.getCurrentThreadCpuTime()-c;
                bytes[s]=bean.getCurrentThreadAllocatedBytes()-b;
                heap[s]=rt.totalMemory()-rt.freeMemory();
                if ((s+1)*STAGE==CUT) cut=h.snapshot();
            }
            require(Arrays.equals(cut,h.snapshot()));
        }

        void save(Path root) throws Exception {
            Files.write(root.resolve("cut.bin"),cut);
            try (BufferedWriter f=Files.newBufferedWriter(root.resolve("trace.csv"))) {
                f.write(Row.HEADER+"\n");
                for (var tick:ticks) f.write(tick.csv()+"\n");
            }
            try (BufferedWriter f=Files.newBufferedWriter(root.resolve("cost.csv"))) {
                f.write("stage,cpu,alloc,heap,setup\n");
                for (int s=0;s<FAN.length;s++)
                    f.write(s+","+cpu[s]+","+bytes[s]+","+heap[s]+","+setup+"\n");
            }
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length!=2) throw new IllegalArgumentException("Replay S|I|F outputDirectory");
        Plan plan=Plan.valueOf(args[0]);
        byte[] first=null;
        for (int n=0;n<=WARMUPS;n++) {
            Trace run=new Trace(plan);
            if (n==0) first=run.cut;
            require(Arrays.equals(first,run.cut));
            if (n==WARMUPS) run.save(Files.createDirectory(Path.of(args[1])));
        }
    }
}
