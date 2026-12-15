package chronon.bench;

import chronon.bridge.BatchBridge;
import chronon.bridge.BatchBridge.Backend;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Random;

/**
 * Paired frame replay. No game classes. The first 4 measured phases share
 * seeds, sensor order, widths and the warmup offset of experiments/02/host.csv.
 */
public final class Compare {
    private static final int N = 384;
    private static final int WARM = 160;
    private static final int SAMPLES = 240;
    private static final List<String> rows = new ArrayList<>();

    private record Sample(long total, long kernel, int dirty, long order) {}

    private static double coord(Random r, int side) {
        return 32 + (r.nextDouble() - .5) * side;
    }

    private static BatchBridge create(int q, int side, Backend backend) {
        BatchBridge batch = new BatchBridge(q, 2*N, backend);
        Random rng = new Random(42);
        for (int i=0; i<q; i++) {
            double x = coord(rng,side), z = coord(rng,side);
            batch.sensor(x-1,z-1,x+1,z+1);
        }
        return batch;
    }

    private static double[][] movements(int side, int rate) {
        Random rng = new Random(100);
        double[] x = new double[N], z = new double[N], scratch = new double[N*4];
        for (int i=0;i<N;i++) {
            x[i] = coord(rng,side);
            z[i] = coord(rng,side);
        }
        double[][] frames = new double[WARM+SAMPLES][];
        for (int t=0;t<frames.length;t++) {
            int k=0;
            for (int i=0;i<N;i++) {
                if (rng.nextInt(1000)>=rate) continue;
                scratch[k++]=x[i];
                scratch[k++]=z[i];
                scratch[k++]=x[i]=coord(rng,side);
                scratch[k++]=z[i]=coord(rng,side);
            }
            frames[t]=Arrays.copyOf(scratch,k);
        }
        return frames;
    }

    private static Sample measure(BatchBridge batch, int q, double[] moves) {
        long start = System.nanoTime();
        for (int i=0;i<moves.length;i+=2) {
            double x=moves[i], z=moves[i+1];
            batch.change(x-.25,z-.25,x+.25,z+.25);
        }
        long packed = System.nanoTime();
        batch.flush();
        long flushed = System.nanoTime();
        long order = 1;
        int count = 0;
        for (int i=0;i<q;i++) {
            boolean dirty = batch.dirty(i);
            if (dirty) count++;
            order = 31*order + (dirty ? 1 : 0);
        }
        return new Sample(System.nanoTime()-start, flushed-packed, count, order);
    }

    private static void compare(String name, int side, int rate, int q, int fork, boolean jit) {
        BatchBridge java = create(q,side,Backend.JAVA);
        BatchBridge rust = create(q,side,Backend.RUST);
        double[][] frames = movements(side,rate);
        int length = jit ? 4000 : frames.length;
        for (int t=0;t<length;t++) {
            double[] moves=frames[t%frames.length];
            boolean javaFirst = (t+fork)%2==0;
            Sample a = measure(javaFirst ? java : rust, q, moves);
            Sample b = measure(javaFirst ? rust : java, q, moves);
            if (a.order!=b.order || a.dirty!=b.dirty) throw new AssertionError(name+" "+t);
            if (jit || t<WARM) continue;
            Sample j = javaFirst ? a : b;
            Sample r = javaFirst ? b : a;
            rows.add(name+","+fork+","+(t-WARM)+","+q+","+(moves.length/4)+","+a.dirty+","
                +a.order+","+javaFirst+","+j.kernel+","+r.kernel+","+j.total+","+r.total);
        }
    }

    public static void main(String[] args) throws IOException {
        int fork = args.length>1 ? Integer.parseInt(args[1]) : 1;
        rows.add("phase,fork,t,q,moved,dirty,hash,java_first,java_flush_ns,rust_flush_ns,java_total_ns,rust_total_ns");
        compare("jit",60,10,1024,fork,true);
        compare("jit",12,750,1024,fork,true);
        compare("spread_low",60,10,1024,fork,false);
        compare("spread_high",60,750,1024,fork,false);
        compare("dense_low",12,10,1024,fork,false);
        compare("dense_high",12,750,1024,fork,false);
        compare("few_queries",60,10,64,fork,false);
        compare("many_queries",60,10,4096,fork,false);
        Path output=Path.of(args[0]).toAbsolutePath();
        Files.createDirectories(output.getParent());
        Files.write(output,rows);
    }
}
