import dev.chronon.api.schedule.TickScheduler;
import java.util.Arrays;

/** Hold the actual writes and registration order fixed. Only external IDs change. */
public final class Mapping {
    static final int N=100000;
    static final int[] COUNTS={100,250,500,750,1000,1563,1564,2000,10000,50000,100000};
    static final int[] RANKS=Matrix.layout(N,1);

    static final class Input {
        final int[] ids = new int[N];
        final TickScheduler.SignalBatch[] batches = new TickScheduler.SignalBatch[3];

        Input(int mode, Matrix.World[] worlds) {
            int[] byRank=Matrix.layout(N,0);
            if (mode==1) {
                for (int i=0;i<N;i++) byRank[i]=N-1-i;
            } else if (mode==2) {
                java.util.Random rng=new java.util.Random(80261216);
                for (int i=N-1;i>0;i--) {
                    int j=rng.nextInt(i+1);
                    int t=byRank[i];
                    byRank[i]=byRank[j];
                    byRank[j]=t;
                }
            }
            for (int i=0;i<N;i++) ids[i]=byRank[RANKS[i]];
            for (int p=1;p<3;p++) {
                TickScheduler.Signal[] table=new TickScheduler.Signal[N];
                for (int rank=0;rank<N;rank++) table[byRank[rank]]=worlds[p].signals[rank];
                batches[p]=worlds[p].clock.signalBatch(table);
            }
        }
    }

    static void step(Matrix.World w, Input in, int p, int k) {
        if (p==0) {
            w.tick(RANKS,k);
        } else {
            for (int i=0;i<k;i++) w.active[RANKS[i]]=true;
            in.batches[p].changed(in.ids,0,k);
            w.clock.step();
        }
    }

    public static void main(String[] args) {
        int fork=Integer.parseInt(args[0]);
        Matrix.World[] worlds={new Matrix.World(N,null),new Matrix.World(N,TickScheduler.QueueMode.BUCKETS),
                new Matrix.World(N,TickScheduler.QueueMode.BITMAP)};
        for (var w:worlds) w.work=1;
        Input[] inputs={new Input(0,worlds),new Input(1,worlds),new Input(2,worlds)};
        Matrix.OUT.println("fork,k,sample,slot,mapping,pos,path,ns,cpu,alloc,calls,hash");
        for (int j=-1;j<COUNTS.length;j++) {
            int k=j<0 ? 2000 : COUNTS[fork==0 ? j : fork==1 ? COUNTS.length-1-j : (j*5+2)%COUNTS.length];
            for (int s=-3;s<(j<0 ? 20 : 12);s++) {
                String maps=Matrix.ORDERS[Math.floorMod(s+fork*2,6)];
                for (int slot=0;slot<3;slot++) {
                    int m=maps.charAt(slot)-'0';
                    String order=Matrix.ORDERS[Math.floorMod(s+fork*2+m,6)];
                    for (int pos=0;pos<3;pos++) {
                        int p=order.charAt(pos)-'0';
                        var w=worlds[p];
                        w.hash=1;
                        w.calls=0;
                        long alloc=Matrix.BEAN.getThreadAllocatedBytes(Matrix.THREAD);
                        long cpu=Matrix.BEAN.getCurrentThreadCpuTime();
                        long start=System.nanoTime();
                        step(w,inputs[m],p,k);
                        long ns=System.nanoTime()-start;
                        cpu=Matrix.BEAN.getCurrentThreadCpuTime()-cpu;
                        alloc=Matrix.BEAN.getThreadAllocatedBytes(Matrix.THREAD)-alloc;
                        w.check(0);
                        if (w.calls!=k) throw new AssertionError("count");
                        if (j>=0 && s>=0) Matrix.OUT.println(fork+","+k+","+s+","+slot+","+m+","+pos+","
                                +p+","+ns+","+cpu+","+alloc+","+w.calls+","+w.hash);
                    }
                    for (var w:worlds) if (w.hash!=worlds[0].hash) throw new AssertionError("order");
                }
            }
            for (var w:worlds) if (!Arrays.equals(w.state,worlds[0].state) ||
                    !Arrays.equals(w.active,worlds[0].active)) throw new AssertionError("state");
        }
        Matrix.OUT.flush();
        if (Matrix.OUT.checkError()) throw new AssertionError("output");
    }
}
