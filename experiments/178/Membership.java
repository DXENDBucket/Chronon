package chronon.live;

import java.io.*;
import java.util.*;
import java.util.zip.GZIPOutputStream;
import java.lang.management.ManagementFactory;

/**
 * Representation-only twin of a cut at time 512. The current one-lever demo
 * cannot produce 800,000 individual hold commands by that point.
 */
public final class Membership {
    static final int N=1_000_000, K=100_000, READS=100_000, MOVES=32;
    static final int[] query=new int[READS];
    static final com.sun.management.ThreadMXBean bean=
        (com.sun.management.ThreadMXBean)ManagementFactory.getThreadMXBean();
    static long alloc() { return bean.getCurrentThreadAllocatedBytes(); }
    static long cpu() { return bean.getCurrentThreadCpuTime(); }
    static long now() { return System.nanoTime(); }
    static void check(boolean ok) { if (!ok) throw new AssertionError(); }
    static int[] choose(char shape) {
        int[] ids=new int[K];
        var bits=new BitSet();
        var rng=new SplittableRandom(179831);
        for (int i=0;i<K;i++) {
            int id=switch(shape) {
                case 'C' -> i;
                case 'S' -> i*10;
                case 'X' -> {
                    int p;
                    do { p=rng.nextInt(N-1); } while(bits.get(p));
                    yield p;
                }
                default -> throw new AssertionError();
            };
            bits.set(id);
            ids[i]=id;
        }
        Arrays.sort(ids);
        return ids;
    }
    static Batch.Image sparse(int[] ids) {
        int[] v=new int[3*K];
        int i=0;
        for (int id:ids) {
            check(id!=N-1);
            v[i++]=id;
            v[i++]=8;
            v[i++]=0;
        }
        int[] h=new Batch(N,2,false).image().head().clone();
        h[3]=512;
        h[4]=N-1;
        h[7]=62*N-K;
        h[9]=Arrays.hashCode(v);
        return new Batch.Image(h,v,new int[0]);
    }
    // Deliberately narrow: only a validated, unsent, common 8-tick offset at this cut.
    static Batch.Image coalesce(Batch.Image source) {
        int[] v=source.other(),h=source.head().clone();
        check(source.mask().length==0 && h[3]==512 && h[5]==0 && h[8]==0);
        var set=new BitSet();
        for (int i=0;i<v.length;i+=3) {
            check(v[i+1]==8 && v[i+2]==0);
            set.set(v[i]);
        }
        int[] mask=new Batch(N,2,false,set).image().mask();
        h[9]=1;
        h[10]=Arrays.hashCode(mask);
        return new Batch.Image(h,new int[0],mask);
    }
    static byte[] body(Batch.Image image) throws IOException {
        var sink=new ByteArrayOutputStream();
        try (var out=new DataOutputStream(sink)) {
            for (var a:List.of(image.head(),image.other(),image.mask())) {
                out.writeInt(a.length);
                for (int x:a) out.writeInt(x);
            }
        }
        return sink.toByteArray();
    }
    static int compress(byte[] data) throws IOException {
        var sink=new ByteArrayOutputStream();
        try (var out=new GZIPOutputStream(sink)) { out.write(data); }
        return sink.size();
    }
    static void verify(Batch a,Batch b) {
        check(a.made()==b.made() && a.sent()==b.sent() && a.time()==b.time());
        for (int i=0;i<N;i++) check(a.balance(i).equals(b.balance(i)));
    }

    static Batch trial(int pair,char shape,char arm,int[] ids,Batch.Image input) throws IOException {
        long start=now();
        Batch.Image image=arm=='G'?coalesce(input):input;
        long after=now();
        Batch b=Batch.restore(image,false);
        long loaded=now();
        long hash=0;
        long base=alloc(),begin=now();
        for (int id:query) {
            var s=b.balance(id);
            hash=31*hash+s.ready();
        }
        long readNs=now()-begin,readB=alloc()-base;
        byte[] raw=body(image);
        long disk=now();
        int gzip=compress(raw);
        long gzipNs=now()-disk;
        long delta=0;
        long c=cpu(),mem=alloc(),a=now();
        for (int k=0;k<MOVES;k++) {
            b.select(ids[k*2713]);
            b.advance(true);
            b.sentOne();
            var v=b.image();
            delta+=v.head()[7]+v.head()[8]+v.head()[9];
        }
        long wall=now()-a,bytes=alloc()-mem,use=cpu()-c;
        check(b.sent()==MOVES && b.time()==544 && delta!=0);
        var result=Batch.restore(b.image(),false);
        verify(result,b);
        if (pair>=0) System.out.println(pair+","+shape+","+arm+","+(after-start)+","+(loaded-after)+","+
            readNs+","+readB+","+hash+","+raw.length+","+gzip+","+gzipNs+","+wall+","+use+","+bytes+","+
            result.made()+","+result.sent()+","+result.changed());
        return result;
    }
    public static void main(String[] args) throws Exception {
        var rng=new SplittableRandom(654018);
        for (int i=0;i<READS;i++) query[i]=rng.nextInt(N);
        System.out.println("pair,shape,arm,recode,restore,reads,read_B,hash,raw,gzip,zip_ns,edits,edit_cpu,edit_B,made,sent,changed");
        for (int pair=-2;pair<3;pair++) {
            for (char shape:(pair==1?"XSC":"CSX").toCharArray()) {
                int[] ids=choose(shape);
                var input=sparse(ids);
                verify(Batch.restore(input,false),Batch.restore(coalesce(input),false));
                boolean flip=(pair&1)!=0;
                var a=trial(pair,shape,flip?'G':'T',ids,input);
                var b=trial(pair,shape,flip?'T':'G',ids,input);
                verify(a,b);
                for (int k=0;k<506;k++) {
                    check(a.advance(false)==b.advance(false));
                    if (a.complete() || b.complete()) break;
                }
                check(a.complete() && b.complete() && a.made()==128*N && b.made()==128*N);
            }
        }
    }
}
