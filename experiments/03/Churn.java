import java.util.*;
import java.io.*;
import java.nio.file.*;
import java.util.zip.GZIPInputStream;

/**
 * Offline oracle for the closed, single-height armor-stand fixture only.
 * Rebuild actual host enumeration order and check every saved fingerprint
 * before reporting opportunities. This is not a timed candidate.
 */
public class Churn {
    static final int N = 384, Q = 1024, WARM = 160, SAMPLES = 240;
    static final int[] SIZES = {1,2,4,8,16};
    final Random rng = new Random(100);
    final double[] x = new double[N], z = new double[N];
    final double[] cx = new double[Q], cz = new double[Q];
    final List<List<Integer>> sections = new ArrayList<>();
    final int[][] old = new int[Q][N];
    final int[] oldCount = new int[Q];
    final int[] ids = new int[N], hits = new int[N];
    final int side;
    final boolean[][] dirty = new boolean[SIZES.length][64*64];

    Churn(boolean dense) {
        side = dense ? 12 : 60;
        for (int i=0;i<16;i++) sections.add(new ArrayList<>());
        for (int i=0;i<N;i++) {
            x[i]=pos(rng);
            z[i]=pos(rng);
            sections.get(section(i)).add(i);
        }
        Random sites = new Random(42);
        for (int q=0; q<Q; q++) {
            cx[q]=pos(sites);
            cz[q]=pos(sites);
        }
    }

    double pos(Random r) { return 32+(r.nextDouble()-.5)*side; }
    int section(int id) { return ((int)x[id]/16)*4+(int)z[id]/16; }

    // All fixture coordinates including extents lie in [0,64).
    boolean cells(int k,double x,double z,double r,boolean mark) {
        int size=SIZES[k];
        for (int iz=(int)(z-r)/size;iz<=(int)(z+r)/size;iz++) {
            for (int ix=(int)(x-r)/size;ix<=(int)(x+r)/size;ix++) {
                if (mark) dirty[k][64*iz+ix]=true;
                else if (dirty[k][64*iz+ix]) return true;
            }
        }
        return false;
    }

    void mark(int i) {
        for (int k=0;k<SIZES.length;k++) cells(k,x[i],z[i],.25,true);
    }

    void run(String phase, int rate, Map<Integer,String[]> ref, PrintWriter out) {
        for (int t=0;t<WARM+SAMPLES;t++) {
            for (boolean[] grid:dirty) Arrays.fill(grid,false);
            int moved=0, crossed=0;
            for (int i=0;i<N;i++) {
                if (rng.nextInt(1000)>=rate) continue;
                moved++;
                int before=section(i);
                mark(i);
                x[i]=pos(rng);
                z[i]=pos(rng);
                mark(i);
                int after=section(i);
                if (before!=after) {
                    crossed++;
                    sections.get(before).remove(Integer.valueOf(i));
                    sections.get(after).add(i);
                }
            }
            int n=0;
            for (var bucket:sections) for (int id:bucket) ids[n++]=id;
            int[] refreshed=new int[SIZES.length];
            int tested=0,returned=0,changed=0;
            long hash=1;
            for (int q=0;q<Q;q++) {
                int count=0, passed=0;
                hash=31*hash-q;
                for (int id:ids) {
                    if (x[id]+.25<=cx[q]-1 || x[id]-.25>=cx[q]+1 ||
                        z[id]+.25<=cz[q]-1 || z[id]-.25>=cz[q]+1) continue;
                    hits[count++]=id;
                    hash=31*hash+(id+1);
                    if (((id+1+t)&1)==0) passed++;
                }
                hash=31*hash-passed;
                for (int j=0;j<count;j++) {
                    int id=hits[j];
                    if (((id+1+t)&1)==0) hash=31*hash+(id+1);
                }
                tested+=count;
                returned+=passed;
                boolean same=Arrays.equals(old[q],0,oldCount[q],hits,0,count);
                if (!same) changed++;
                System.arraycopy(hits,0,old[q],0,count);
                oldCount[q]=count;
                if (t<WARM) continue;
                for (int k=0;k<SIZES.length;k++) {
                    if (cells(k,cx[q],cz[q],1,false)) refreshed[k]++;
                    else if (!same) throw new AssertionError("missed invalidation "+q);
                }
            }
            if (t<WARM) continue;
            String[] r=ref.get(t-WARM);
            if (r==null || moved!=Integer.parseInt(r[15]) || crossed!=Integer.parseInt(r[16]) ||
                Q-refreshed[2]!=Integer.parseInt(r[17]) || tested!=Integer.parseInt(r[18]) ||
                returned!=Integer.parseInt(r[19]) || hash!=Long.parseLong(r[20]))
                throw new AssertionError(phase+" diverged at "+(t-WARM));
            out.print(phase+","+(t-WARM)+","+moved+","+crossed+","+tested+","+returned+","+hash+","+changed);
            for (int value:refreshed) out.print(","+value);
            out.println();
        }
    }

    public static void main(String[] args) throws Exception {
        Path root=Path.of("experiments");
        Map<String,Map<Integer,String[]>> ref=new HashMap<>();
        try (var in=new BufferedReader(new InputStreamReader(new GZIPInputStream(
                Files.newInputStream(root.resolve("01/results/latency/1-index.csv.gz")))))) {
            in.readLine();
            for (String line;(line=in.readLine())!=null;) {
                String[] r=line.split(",");
                ref.computeIfAbsent(r[0], k -> new HashMap<>()).put(Integer.parseInt(r[7]),r);
            }
        }
        var data=new StringWriter();
        try (var out=new PrintWriter(data)) {
            out.println("phase,t,moved,crossed,tested,returned,hash,changed,dirty1,dirty2,dirty4,dirty8,dirty16");
            for (String name:List.of("spread_low","spread_high","dense_low","dense_high")) {
                new Churn(name.startsWith("dense")).run(name,name.endsWith("high")?750:10,ref.get(name),out);
            }
        }
        Files.writeString(root.resolve("03/churn.csv"),data.toString().replace("\r\n","\n"));
        System.out.println("960 host ticks matched, 983040 ordered comparisons, no missed changes");
    }
}
