import java.io.*;
import java.nio.ByteBuffer;
import java.nio.file.*;
import java.util.Arrays;
import java.util.concurrent.*;
import net.minecraft.world.level.ChunkPos;

/** Real files in freshly created private directories. No retry on an uncertain outcome. */
final class Guard42 {
    static void check(boolean ok,String name) { Replay42.check(ok,name); }
    interface Action { void run() throws IOException; }
    static void fails(Action a) {
        try { a.run(); throw new AssertionError("expected failure"); }
        catch (IOException expected) { }
    }

    static void ordered(Replay42 src,Path dir,int arm,int mode) throws Exception {
        var path=Files.copy(src.before,dir.resolve("r.6.6.mca"));
        byte[] header=Arrays.copyOf(Files.readAllBytes(path),8192);
        try (var s=new Store42(path,arm)) {
            for (int r=0;r<13;r++) {
                for (var e:src.input[mode][r]) {
                    var pos=e.pos();
                    int at=Store42.slot(pos)*4;
                    int old=s.location(pos),oldStamp=s.stamp(pos),hits=s.hits;
                    s.io.reset();
                    int lo=Store42.nowSeconds();
                    s.save(pos,e.tag());
                    int hi=Store42.nowSeconds();
                    boolean same=r>0 && Arrays.equals(e.raw(),src.input[mode][r-1][index(src.input[mode][r-1],pos)].raw());
                    boolean keep=same && arm>=2;
                    check(s.hits-hits==(same && arm>0?1:0),"classification");
                    check(s.io.data==(keep?0:1) && (old==s.location(pos))==keep,"placement");
                    check(s.io.heads==(keep && arm==3 && oldStamp==s.stamp(pos)?0:1),"timestamp decision");
                    var bytes=Files.readAllBytes(path);
                    Replay42.readback(ByteBuffer.wrap(bytes),e,lo,hi);
                    ByteBuffer.wrap(header).putInt(at,s.location(pos)).putInt(at+4096,s.stamp(pos));
                    check(Arrays.equals(header,0,8192,bytes,0,8192),"unrelated header bytes");
                }
                if (r==0 || mode>=3) s.flush();
            }
            if (mode<3) s.flush();
        }
        Files.delete(path);
    }

    static int index(Replay42.Item[] entries,ChunkPos pos) {
        for (int i=0;i<entries.length;i++) if (entries[i].pos().equals(pos)) return i;
        throw new AssertionError("unknown position");
    }

    static void lifecycle(Replay42 src,Path dir,int arm) throws Exception {
        var a=src.input[5][1][0];
        var b=src.input[5][2][0];
        var other=src.input[5][1][1];
        var p=a.pos();
        check(p.equals(b.pos()) && a.frame().length==b.frame().length && !Arrays.equals(a.raw(),b.raw()),"equal size");
        var path=dir.resolve("r.6.6.mca");
        var external=dir.resolve("c."+p.x+"."+p.z+".mcc");
        try (var s=new Store42(path,arm)) {
            s.save(p,a.tag());
            s.save(p,b.tag());
            check(s.hits==0,"changed but same length");
            Files.createFile(external);
            s.save(p,b.tag());
            check(!Files.exists(external) && s.hits==1,"external cleanup");
            s.clear(p);
            check(!s.hasChunk(p) && s.retained==0,"clear");
            s.save(other.pos(),other.tag());
            s.clear(other.pos());
            s.save(p,b.tag());
            check(s.hits==1 && !s.hasChunk(other.pos()),"departure and arrival");
            s.invalidate();
            s.save(p,b.tag());
            check(s.hits==1,"invalidated");
            s.flush();
        }
        // An old header must be advanced even when the next two saves have identical payload.
        try (var s=new Store42(path,arm)) {
            s.save(p,b.tag());
            check(s.hits==0,"reopen");
            if (arm==3) {
                int old=s.stamp(p);
                long limit=System.nanoTime()+3_000_000_000L;
                while (Store42.nowSeconds()==old && System.nanoTime()<limit) Thread.sleep(5);
                s.io.reset();
                s.save(p,b.tag());
                check(s.io.heads==1 && s.stamp(p)!=old,"cross second");
            }
            Files.createFile(Files.createDirectory(external).resolve("marker"));
            fails(()->s.save(p,b.tag()));
            check(s.retained==0,"cleanup failed");
            fails(()->s.save(p,a.tag()));
            Files.delete(external.resolve("marker"));
            Files.delete(external);
        }
        Files.delete(path);
    }

    static void fault(Replay42 src,Path dir,int arm,Channel42.Fault fault) throws Exception {
        var path=dir.resolve("r.6.6.mca");
        var a=src.input[5][1][0];
        var b=src.input[5][2][0];
        var p=a.pos();
        try (var s=new Store42(path,arm)) {
            s.save(p,a.tag());
            s.io.fault=fault;
            if (fault==Channel42.Fault.FORCE) fails(s::flush);
            else if (arm==2 && fault.name().endsWith("HEAD")) fails(()->s.save(p,a.tag()));
            else fails(()->s.save(p,b.tag()));
            check(s.retained==0,"poisoned cache");
            s.io.fault=Channel42.Fault.NONE;
            fails(()->s.save(p,a.tag()));
        }
        // Reconcile the visible version by reopening. Never assume the attempted write was absent.
        try (var s=new Store42(path,arm)) {
            byte[] data=Files.readAllBytes(path);
            int at=(s.location(p)>>>8)*4096;
            check(at>=8192 && (ByteBuffer.wrap(data,at,a.frame().length).equals(ByteBuffer.wrap(a.frame()))
                    || ByteBuffer.wrap(data,at,b.frame().length).equals(ByteBuffer.wrap(b.frame()))),"reopen contents");
            s.save(p,b.tag());
            check(s.hits==0,"cold retry");
            s.flush();
        }
        Files.delete(path);
    }

    static void inflight(Replay42 src,Path dir,int arm) throws Exception {
        var path=dir.resolve("r.6.6.mca");
        var a=src.input[5][1][0];
        var b=src.input[5][2][0];
        var p=a.pos();
        try (var s=new Store42(path,arm); var workers=Executors.newFixedThreadPool(2)) {
            s.save(p,a.tag());
            var in=s.io.entered=new CountDownLatch(1);
            var go=s.io.proceed=new CountDownLatch(1);
            var waiting=new CountDownLatch(1);
            Future<?> first=workers.submit(()->{ s.save(p,b.tag()); return null; });
            Future<?> next;
            try {
                check(in.await(5,TimeUnit.SECONDS),"no write");
                next=workers.submit(()->{ waiting.countDown(); s.save(p,a.tag()); return null; });
                check(waiting.await(5,TimeUnit.SECONDS) && !next.isDone(),"in flight");
            } finally { go.countDown(); }
            first.get();
            next.get();
            check(s.hits==0,"stale hit");
            Replay42.readback(ByteBuffer.wrap(Files.readAllBytes(path)),a,0,Integer.MAX_VALUE);
        }
        Files.delete(path);
    }

    public static void main(String[] args) throws Exception {
        var root=Path.of(args[0]);
        var dir=Files.createTempDirectory(root,"contracts");
        for (int trace:new int[]{0,3,4}) {
            var src=new Replay42(root,trace);
            for (int arm=0;arm<4;arm++) for (int mode=0;mode<6;mode++) ordered(src,dir,arm,mode);
            if (trace!=0) continue;
            for (int arm=1;arm<=3;arm++) {
                lifecycle(src,dir,arm);
                inflight(src,dir,arm);
                for (var fault:Channel42.Fault.values()) if (fault!=Channel42.Fault.NONE) fault(src,dir,arm,fault);
            }
        }
        Files.delete(dir);
        System.out.println("GUARDS_OK 18720 21 3");
    }
}
