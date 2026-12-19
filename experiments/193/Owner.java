import com.sun.management.ThreadMXBean;
import java.io.BufferedWriter;
import java.lang.management.ManagementFactory;
import java.nio.ByteBuffer;
import java.nio.file.*;
import java.util.Arrays;
import java.util.zip.CRC32C;

/** Closed-world ownership experiment. The only inputs are a start state and public commands. */
public final class Owner {
    static final int N=8192, M=27, STEP=128, LINES=100_000_000, MAGIC=0x43480193;
    static final int[] FAN={1,32,64,3,3,3,3,3, 3,3,3};
    static final int[] PAIRS={0,0,0,1,256,256,4096,1, 0,0,1};
    static final int[] CUTS={512,1024,1153};
    static final int END=FAN.length*STEP;
    static final int WARMUPS=3;

    static void require(boolean ok) { if (!ok) throw new IllegalStateException("invalid stock, cut or ownership"); }
    // One opaque, unique component identity per lane. Plain stone has identity zero.
    static int decorated(int lane) { return ((lane+1)<<7)|1; }
    static int crc(byte[] data,int end) {
        CRC32C checksum=new CRC32C();
        checksum.update(data,0,end);
        return (int)checksum.getValue();
    }

    static final class Row {
        static final String HEADER="step,wave,production,inserted,taken,sent,admitted,delivered,work,records,"
            +"checks,hash,subscribers,answer,intermediate,edits,queries,probes,materialized,validated,expanded,"
            +"storage_B,alias,slot_order,checksum,begin,wall,move_ns,view_ns";
        int step,wave,inserted,taken,sent,admitted,delivered,work,records,checks,subscribers,edits;
        int queries,probes,materialized,validated,expanded,storage,alias,checksum;
        long production,hash,answer,intermediate,order,begin,wall,move,view;
        String csv() {
            return step+","+wave+","+production+","+inserted+","+taken+","+sent+","+admitted+","+delivered+","
                +work+","+records+","+checks+","+hash+","+subscribers+","+answer+","+intermediate+","+edits+","
                +queries+","+probes+","+materialized+","+validated+","+expanded+","+storage+","+alias+","
                +order+","+checksum+","+begin+","+wall+","+move+","+view;
        }
    }

    /**
     * A: 27 words per lane. B: a nonnegative head word certifies that all other slots are
     * empty and the stack is plain. Escaped references revoke this certificate permanently.
     */
    static final class Bank {
        final int[] head;
        int[] slots;
        final int[] cache=new int[N];
        final boolean[] valid=new boolean[N];
        int depth,expanded;
        boolean escaped;

        Bank(boolean compact) {
            head=compact?new int[N]:null;
            if (!compact) {
                slots=new int[N*M];
                expanded=N;
            }
        }
        int storage() { return 5*N+(head!=null?4*N:0)+(slots!=null?4*N*M:0); }
        boolean packed(int i) { return head!=null && head[i]>=0; }

        void expand(int i,Row r) {
            if (slots==null) slots=new int[N*M];
            int k=i*M;
            slots[k]=head[i];
            Arrays.fill(slots,k+1,k+M,0);
            head[i]=-1;
            expanded++;
            r.materialized+=M;
        }

        int get(int i,int k) {
            return packed(i)?(k==0?head[i]:0):slots[i*M+k];
        }
        void set(int i,int k,int value,Row r) {
            require((value>=0 && value<=64) || value==decorated(i));
            if (packed(i)) {
                if (k==0 && value<=64) { head[i]=value; return; }
                expand(i,r);
            }
            slots[i*M+k]=value;
            valid[i]=false;
        }
        int count(int i,Row r) {
            if (packed(i)) return head[i];
            if (valid[i]) return cache[i];
            int sum=0;
            for (int k=i*M;k<(i+1)*M;k++) {
                int v=slots[k];
                require(v>=0);
                if (v<=64) sum+=v;
                else require(v==decorated(i));
            }
            r.queries++;
            if (depth==0 && !escaped) {
                cache[i]=sum;
                valid[i]=true;
            }
            return sum;
        }
        // Only a proven synchronous, reference-free callback can promise retain=false.
        int[] open(boolean retain,Row r) {
            if (depth==0 && !escaped) {
                Arrays.fill(valid,false);
                if (head!=null) for (int i=0;i<N;i++) if (packed(i)) expand(i,r);
            }
            depth++;
            escaped|=retain;
            return slots;
        }
        void close(Row r) {
            require(depth>0);
            if (--depth!=0 || escaped || head==null) return;
            for (int i=0;i<N;i++) {
                int k=i*M, first=slots[k];
                boolean fits=first>=0 && first<=64;
                for (int j=1;j<M;j++) fits&=slots[k+j]==0;
                if (fits) {
                    head[i]=first;
                    expanded--;
                }
            }
            r.validated+=N*M;
        }
    }

    static final class World {
        final Bank bank;
        final byte[] input=new byte[N*M], waiting=new byte[N], ready=new byte[N];
        final int[] hand=new int[N];
        int[] retained;
        int wave,admitted,delivered,work,checksum;
        long production;
        byte[] ledger;
        World(boolean compact) {
            bank=new Bank(compact);
            for (int i=0;i<N;i++) hand[i]=decorated(i);
        }

        void publish() {
            ByteBuffer b=ByteBuffer.allocate(4*(11+N+3*work));
            b.putInt(0x43480401).putInt(N).putInt(LINES).putInt(1).putInt(wave);
            b.putLong(admitted).putLong(delivered).putInt(work);
            for (int i=0;i<N;i++) b.putInt(i);
            for (int i=0;i<N;i++) if (waiting[i]!=0)
                b.putInt(i).putInt(waiting[i]).putInt(1);
            require(b.remaining()==4);
            checksum=crc(b.array(),b.position());
            ledger=b.putInt(checksum).array();
        }

        void pulse(Row r) {
            if (wave<127) for (int i=wave%8;i<N;i+=8) {
                int k=i*M+26;
                require(input[k]==0);
                input[k]=1;
                r.inserted++;
            }
            boolean paid=wave<128;
            if (paid) { wave++; production+=LINES; }
            for (int i=0;i<N;i++) {
                ready[i]+=waiting[i];
                waiting[i]=0;
            }
            work=0;
            for (int i=0;i<N;i++) {
                int gave=0,took=0;
                if (ready[i]>0) {
                    // The main schedule never saturates the first slot.
                    int have=bank.get(i,0);
                    require(have>=0 && have<64);
                    bank.set(i,0,have+1,r);
                    require(bank.get(i,0)==have+1);
                    ready[i]--; gave=1; delivered++; r.sent++;
                    r.probes+=2;
                }
                for (int k=i*M;k<(i+1)*M;k++) {
                    if (input[k]!=0) {
                        input[k]--; waiting[i]=1; took=1;
                        work++; admitted++; r.taken++;
                        break;
                    }
                }
                require(ready[i]==0);
                r.hash=r.hash*1_000_003+31L*(31L*(31L*i+gave)+took)+waiting[i];
                r.checks++;
            }
            require(admitted-delivered==work);
            if (paid || r.taken+r.sent>0) publish();
        }

        static void transfer(int[] raw,int from,int to) {
            int a=raw[from*M], b=raw[to*M];
            require(a>0 && a<=64 && b>=0 && b<64);
            raw[from*M]=a-1;
            raw[to*M]=b+1;
            require(raw[from*M]==a-1 && raw[to*M]==b+1);
        }

        void relay(int stage,int reader,Row r) {
            int pairs=PAIRS[stage], flip=reader-1;
            if (stage==7) {
                // Only the external driver knows these coordinates. The bridge must expose all slots.
                int[] raw=bank.open(false,r);
                try { transfer(raw,flip,1-flip); } finally { bank.close(r); }
            } else if (stage==10) {
                if (retained==null) {
                    retained=bank.open(true,r);
                    bank.close(r);
                }
                // This mutation is deliberately issued *after* the checkout ended.
                transfer(retained,flip,1-flip);
            } else {
                int stride=stage==5?32:2;
                for (int k=0;k<pairs;k++) {
                    int from=k*stride+flip,to=k*stride+1-flip;
                    int a=bank.get(from,0),b=bank.get(to,0);
                    require(a>0 && a<=64 && b>=0 && b<64);
                    bank.set(from,0,a-1,r);
                    bank.set(to,0,b+1,r);
                    require(bank.get(from,0)==a-1 && bank.get(to,0)==b+1);
                }
            }
            r.edits+=2*pairs;
            r.probes+=4*pairs;
        }

        // Put a decorated stack in slot 0 and shift plain stone to 17. Reverse on the next tick.
        void swap(int lanes,Row r) {
            for (int i=0;i<lanes;i++) {
                int a=bank.get(i,0), b=bank.get(i,17);
                if (hand[i]!=0) {
                    require(hand[i]==decorated(i) && a>0 && a<=64 && b==0);
                    bank.set(i,17,a,r);
                    bank.set(i,0,hand[i],r);
                    hand[i]=0;
                } else {
                    require(a==decorated(i) && b>0 && b<=64);
                    hand[i]=a;
                    bank.set(i,0,b,r);
                    bank.set(i,17,0,r);
                }
                int first=bank.get(i,0),later=bank.get(i,17);
                r.order=r.order*1_000_003+((first*67L+later)*1_000_003+hand[i]);
                r.edits+=2;
                r.probes+=4;
            }
        }

        void tick(int t,Row r) {
            int stage=t/STEP;
            r.step=t+1;
            if (t%8==0) pulse(r);
            long at=System.nanoTime();
            r.subscribers=FAN[stage];
            for (int reader=0;reader<r.subscribers;reader++) {
                if (reader>0 && PAIRS[stage]!=0) {
                    long start=System.nanoTime();
                    relay(stage,reader,r);
                    r.move+=System.nanoTime()-start;
                } else if (reader==1 && (stage==8 || stage==9)) {
                    long start=System.nanoTime();
                    swap(stage==8?1:N,r);
                    r.move+=System.nanoTime()-start;
                }
                long h=0;
                int limit=1+reader%16;
                for (int i=0;i<N;i++) {
                    int value=bank.count(i,r);
                    h=h*31L+value*2L+(value>=limit?1:0);
                }
                if (reader==1) r.intermediate=h;
                r.answer=r.answer*1_000_003+h+reader;
            }
            r.view=System.nanoTime()-at-r.move;
            r.wave=wave; r.production=production;
            r.admitted=admitted; r.delivered=delivered;
            r.work=r.records=work; r.checksum=checksum;
            r.expanded=bank.expanded; r.storage=bank.storage();
            r.alias=bank.escaped?1:0;
        }

        // A checkpoint includes every lane, component reference and in-flight input.
        byte[] freeze(int t) {
            require(bank.depth==0 && !bank.escaped);
            boolean packed=bank.head!=null;
            int words=packed?N+M*bank.expanded:N*M;
            ByteBuffer b=ByteBuffer.allocate(20+ledger.length+input.length+4*(N+words));
            b.putInt(MAGIC).putInt(t).putInt(packed?1:0).putInt(ledger.length);
            b.put(ledger).put(input);
            for (int tag:hand) b.putInt(tag);
            for (int i=0;i<N;i++) {
                if (packed) b.putInt(bank.head[i]);
                if (!bank.packed(i)) for (int k=0;k<M;k++) b.putInt(bank.get(i,k));
            }
            require(b.remaining()==4);
            return b.putInt(crc(b.array(),b.position())).array();
        }

        int restore(byte[] data) {
            ByteBuffer b=ByteBuffer.wrap(data);
            require(data.length>20 && crc(data,data.length-4)==b.getInt(data.length-4));
            require(b.getInt()==MAGIC);
            int t=b.getInt(),layout=b.getInt(),bytes=b.getInt();
            require(Arrays.stream(CUTS).anyMatch(k->k==t) && (layout==0 || layout==1));
            require(bytes>=4*(11+N) && bytes<=4*(11+4*N));
            ledger=new byte[bytes];
            b.get(ledger);
            ByteBuffer words=ByteBuffer.wrap(ledger);
            require(words.getInt()==0x43480401 && words.getInt()==N && words.getInt()==LINES && words.getInt()==1);
            wave=words.getInt(); production=(long)wave*LINES;
            admitted=Math.toIntExact(words.getLong()); delivered=Math.toIntExact(words.getLong());
            work=words.getInt();
            require(wave==Math.min(128,(t+7)/8) && work>=0 && work<=N && work==admitted-delivered);
            for (int i=0;i<N;i++) require(words.getInt()==i);
            for (int n=0;n<work;n++) {
                int i=words.getInt();
                require(i>=0 && i<N && waiting[i]==0 && words.getInt()==1 && words.getInt()==1);
                waiting[i]=1;
            }
            checksum=words.getInt();
            require(words.remaining()==0 && checksum==crc(ledger,bytes-4));
            b.get(input);
            for (byte x:input) require(x==0);
            for (int i=0;i<N;i++) hand[i]=b.getInt();
            Row row=new Row();
            int total=0;
            for (int i=0;i<N;i++) {
                int head=layout==1?b.getInt():-1;
                require(head>=-1 && head<=64);
                int plain=0,tags=0;
                for (int k=0;k<M;k++) {
                    int value=head<0?b.getInt():k==0?head:0;
                    if (value==decorated(i)) tags++;
                    else { require(value>=0 && value<=64); plain+=value; }
                    if (value!=0) bank.set(i,k,value,row);
                }
                require(tags+(hand[i]==decorated(i)?1:0)==1 && (hand[i]==0 || hand[i]==decorated(i)));
                total+=plain;
            }
            require(b.remaining()==4 && total==delivered);
            return t;
        }
    }

    static final class Run {
        final Row[] rows=new Row[END];
        final long[] cpu=new long[FAN.length], alloc=cpu.clone(), heap=cpu.clone(), freeze=cpu.clone();
        final byte[][] cuts=new byte[CUTS.length][];
        final int begin;
        final long setup;

        Run(boolean compact,byte[] prior) {
            var bean=(ThreadMXBean)ManagementFactory.getThreadMXBean();
            require(bean.isThreadCpuTimeEnabled() && bean.isThreadAllocatedMemoryEnabled());
            for (int i=0;i<END;i++) rows[i]=new Row();
            var rt=Runtime.getRuntime();
            long start=System.nanoTime();
            World w=new World(compact);
            begin=prior==null?0:w.restore(prior);
            setup=System.nanoTime()-start;
            int s=begin/STEP;
            long c=bean.getCurrentThreadCpuTime(),m=bean.getCurrentThreadAllocatedBytes();
            for (int i=begin;i<END;i++) {
                s=i/STEP;
                Row r=rows[i];
                long t=System.nanoTime();
                w.tick(i,r);
                r.begin=t-start;
                r.wall=System.nanoTime()-t;
                for (int k=0;k<CUTS.length;k++) if (i+1==CUTS[k]) {
                    long a=System.nanoTime();
                    cuts[k]=w.freeze(i+1);
                    freeze[s]+=System.nanoTime()-a;
                }
                if (i%STEP==STEP-1) {
                    cpu[s]=bean.getCurrentThreadCpuTime()-c;
                    alloc[s]=bean.getCurrentThreadAllocatedBytes()-m;
                    heap[s]=rt.totalMemory()-rt.freeMemory();
                    c=bean.getCurrentThreadCpuTime();
                    m=bean.getCurrentThreadAllocatedBytes();
                }
            }
            require(w.delivered==130048 && w.work==0 && w.production==128L*LINES);
            for (int i=0;i<N;i++) {
                int n=i%8==7?15:16;
                require(w.hand[i]==decorated(i) && w.bank.get(i,0)==n);
                for (int k=1;k<M;k++) require(w.bank.get(i,k)==0);
            }
        }

        void save(Path dir) throws Exception {
            for (int k=0;k<CUTS.length;k++) if (cuts[k]!=null) Files.write(dir.resolve(CUTS[k]+".bin"),cuts[k]);
            try (BufferedWriter out=Files.newBufferedWriter(dir.resolve("ticks.csv"))) {
                out.write(Row.HEADER+"\n");
                for (int t=begin;t<END;t++) out.write(rows[t].csv()+"\n");
            }
            try (BufferedWriter out=Files.newBufferedWriter(dir.resolve("cost.csv"))) {
                out.write("stage,cpu,alloc,heap,freeze,setup\n");
                for (int s=begin/STEP;s<FAN.length;s++)
                    out.write(s+","+cpu[s]+","+alloc[s]+","+heap[s]+","+freeze[s]+","+setup+"\n");
            }
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length<2 || args.length>3) throw new IllegalArgumentException("Owner A|B outputDirectory [cut]");
        boolean compact=switch(args[0]) {
            case "A" -> false;
            case "B" -> true;
            default -> throw new IllegalArgumentException("expected A or B");
        };
        byte[] prior=args.length==3?Files.readAllBytes(Path.of(args[2])):null;
        if (prior==null) for (int i=0;i<WARMUPS;i++) new Run(compact,null);
        new Run(compact,prior).save(Files.createDirectory(Path.of(args[1])));
    }
}
